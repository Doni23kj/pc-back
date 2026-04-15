from drf_spectacular.utils import extend_schema
from rest_framework import mixins, status, viewsets
from rest_framework.generics import GenericAPIView, RetrieveAPIView
from rest_framework.response import Response

from .models import Cart, Category, Order, Page, Product
from .serializers import (
    CartSerializer,
    CartWriteSerializer,
    CategorySerializer,
    ConfiguratorCheckSerializer,
    ConfiguratorCheckResultSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    PageSerializer,
    ProductSerializer,
)
from .services import check_compatibility


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    lookup_field = "slug"


class ProductViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSerializer
    queryset = Product.objects.all()

    def get_queryset(self):
        queryset = super().get_queryset()
        product_type = self.request.query_params.get("product_type") or self.request.query_params.get(
            "type"
        )

        if product_type in {
            Product.ProductType.COMPONENT,
            Product.ProductType.READY_PC,
        }:
            queryset = queryset.filter(product_type=product_type)

        return queryset


class ConfiguratorCompatibilityCheckView(GenericAPIView):
    serializer_class = ConfiguratorCheckSerializer

    @extend_schema(
        request=ConfiguratorCheckSerializer,
        responses=ConfiguratorCheckResultSerializer,
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = check_compatibility(serializer.validated_data["skus"])
        return Response(result)


class CartViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    lookup_field = "uuid"
    queryset = Cart.objects.prefetch_related("items__product")

    def get_serializer_class(self):
        if self.action in {"create", "update", "partial_update"}:
            return CartWriteSerializer
        return CartSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = serializer.save()
        output = CartSerializer(cart, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        cart = serializer.save()
        output = CartSerializer(cart, context=self.get_serializer_context())
        return Response(output.data)


class OrderViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    lookup_field = "uuid"
    queryset = Order.objects.prefetch_related("items")

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        return OrderSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = serializer.save()
        output = OrderSerializer(order, context=self.get_serializer_context())
        return Response(output.data, status=status.HTTP_201_CREATED)


class PageDetailView(RetrieveAPIView):
    serializer_class = PageSerializer
    lookup_field = "slug"
    queryset = Page.objects.filter(is_published=True).prefetch_related("blocks")
