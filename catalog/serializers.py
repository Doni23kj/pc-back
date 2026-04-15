from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .models import Cart, CartItem, Category, Order, OrderItem, Page, PageBlock, Product
from .services import create_order_from_cart, sync_cart_items


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class ProductSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ("id", "sku", "name", "price", "product_type", "specs")


class CartItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ("id", "product", "quantity", "line_total")

    def get_line_total(self, obj) -> Decimal:
        return obj.product.price * obj.quantity


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_amount = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ("uuid", "status", "items", "total_amount", "created_at", "updated_at")

    def get_total_amount(self, obj) -> Decimal:
        return sum(
            (item.product.price * item.quantity for item in obj.items.all()),
            start=Decimal("0.00"),
        )


class CartItemInputSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=64)
    quantity = serializers.IntegerField(min_value=1)


class CartWriteSerializer(serializers.ModelSerializer):
    items = CartItemInputSerializer(many=True)

    class Meta:
        model = Cart
        fields = ("uuid", "items")
        read_only_fields = ("uuid",)

    def create(self, validated_data):
        items = validated_data.pop("items", [])
        cart = Cart.objects.create()
        prepared_items = self._prepare_items(items)
        return sync_cart_items(cart=cart, items=prepared_items)

    def update(self, instance, validated_data):
        items = validated_data.pop("items", [])
        prepared_items = self._prepare_items(items)
        try:
            return sync_cart_items(cart=instance, items=prepared_items)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages[0]}) from exc

    def _prepare_items(self, items: list[dict]) -> list[dict]:
        merged_by_sku: dict[str, int] = {}
        for item in items:
            sku = item["sku"].strip()
            merged_by_sku[sku] = merged_by_sku.get(sku, 0) + item["quantity"]

        products = Product.objects.in_bulk(merged_by_sku.keys(), field_name="sku")
        missing_skus = [sku for sku in merged_by_sku if sku not in products]
        if missing_skus:
            raise serializers.ValidationError(
                {"items": f"Products not found for SKU: {', '.join(sorted(missing_skus))}."}
            )

        return [
            {"product": products[sku], "quantity": quantity}
            for sku, quantity in merged_by_sku.items()
        ]


class OrderItemSerializer(serializers.ModelSerializer):
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ("id", "sku", "name", "price", "quantity", "line_total")

    def get_line_total(self, obj) -> Decimal:
        return obj.price * obj.quantity


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = (
            "uuid",
            "status",
            "customer_name",
            "customer_email",
            "customer_phone",
            "comment",
            "config_json",
            "total_amount",
            "items",
            "created_at",
            "updated_at",
        )


class OrderCreateSerializer(serializers.Serializer):
    cart_uuid = serializers.UUIDField(required=False)
    customer_name = serializers.CharField(max_length=255)
    customer_email = serializers.EmailField()
    customer_phone = serializers.CharField(max_length=32)
    comment = serializers.CharField(required=False, allow_blank=True)
    config_json = serializers.JSONField(required=False)

    def create(self, validated_data):
        cart = None
        cart_uuid = validated_data.get("cart_uuid")
        if cart_uuid:
            try:
                cart = Cart.objects.prefetch_related("items__product").get(uuid=cart_uuid)
            except Cart.DoesNotExist as exc:
                raise serializers.ValidationError({"cart_uuid": "Cart not found."}) from exc

        try:
            return create_order_from_cart(
                cart=cart,
                customer_name=validated_data["customer_name"],
                customer_email=validated_data["customer_email"],
                customer_phone=validated_data["customer_phone"],
                comment=validated_data.get("comment", ""),
                config_json=validated_data.get("config_json", {}),
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"detail": exc.messages[0]}) from exc

    def validate(self, attrs):
        if not attrs.get("cart_uuid") and not attrs.get("config_json"):
            raise serializers.ValidationError(
                {"detail": "Provide either cart_uuid or config_json."}
            )
        return attrs


class ConfiguratorCheckSerializer(serializers.Serializer):
    skus = serializers.ListField(
        child=serializers.CharField(max_length=64),
        allow_empty=False,
    )


class ConfiguratorCheckResultSerializer(serializers.Serializer):
    status = serializers.CharField()
    is_compatible = serializers.BooleanField()
    errors = serializers.ListField(child=serializers.CharField())
    warnings = serializers.ListField(child=serializers.CharField())
    checks = serializers.JSONField()
    resolved_products = serializers.JSONField()


class PageBlockSerializer(serializers.ModelSerializer):
    class Meta:
        model = PageBlock
        fields = ("id", "title", "type", "content", "sort_order")


class PageSerializer(serializers.ModelSerializer):
    blocks = PageBlockSerializer(many=True, read_only=True)

    class Meta:
        model = Page
        fields = ("title", "slug", "is_published", "blocks")
