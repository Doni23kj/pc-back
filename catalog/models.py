import uuid
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models


class Category(models.Model):
    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Brand(models.Model):
    name = models.CharField(max_length=255)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return self.name


class Product(models.Model):
    class ProductType(models.TextChoices):
        COMPONENT = "component", "Component"
        READY_PC = "ready_pc", "Ready PC"

    sku = models.CharField(max_length=64, unique=True)
    name = models.CharField(max_length=255)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    product_type = models.CharField(
        max_length=20,
        choices=ProductType.choices,
    )
    specs = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("name",)

    def __str__(self) -> str:
        return f"{self.sku} - {self.name}"


class ProductImage(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="images",
    )

    class Meta:
        ordering = ("id",)

    def __str__(self) -> str:
        return f"Image #{self.pk or 'new'} for {self.product}"


class ReadyPCItem(models.Model):
    ready_pc = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="ready_pc_items",
    )
    component = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="component_in_ready_pcs",
    )
    component_type = models.CharField(max_length=64)

    class Meta:
        ordering = ("ready_pc", "component_type", "component")

    def clean(self) -> None:
        if self.ready_pc_id and self.ready_pc.product_type != Product.ProductType.READY_PC:
            raise ValidationError(
                {"ready_pc": "ready_pc must reference a product with product_type='ready_pc'."}
            )
        if self.component_id and self.component.product_type != Product.ProductType.COMPONENT:
            raise ValidationError(
                {
                    "component": (
                        "component must reference a product with "
                        "product_type='component'."
                    )
                }
            )

    def __str__(self) -> str:
        return f"{self.ready_pc} -> {self.component_type}: {self.component}"


class ComponentAlternative(models.Model):
    ready_pc = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="component_alternatives",
    )
    base_component = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="base_component_alternatives",
    )
    alternative_component = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="alternative_component_options",
    )

    class Meta:
        ordering = ("ready_pc", "base_component", "alternative_component")

    def clean(self) -> None:
        if self.ready_pc_id and self.ready_pc.product_type != Product.ProductType.READY_PC:
            raise ValidationError(
                {"ready_pc": "ready_pc must reference a product with product_type='ready_pc'."}
            )
        if (
            self.base_component_id
            and self.base_component.product_type != Product.ProductType.COMPONENT
        ):
            raise ValidationError(
                {
                    "base_component": (
                        "base_component must reference a product with "
                        "product_type='component'."
                    )
                }
            )
        if (
            self.alternative_component_id
            and self.alternative_component.product_type != Product.ProductType.COMPONENT
        ):
            raise ValidationError(
                {
                    "alternative_component": (
                        "alternative_component must reference a product with "
                        "product_type='component'."
                    )
                }
            )

    def __str__(self) -> str:
        return (
            f"{self.ready_pc}: {self.base_component} -> {self.alternative_component}"
        )


class ImportJobLog(models.Model):
    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"

    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="catalog_import_jobs",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.RUNNING,
    )
    spreadsheet_id = models.CharField(max_length=255)
    sheet_name = models.CharField(max_length=255, default="Components")
    sheet_range = models.CharField(max_length=255, default="Components!A:ZZ")
    processed_rows = models.PositiveIntegerField(default=0)
    created_count = models.PositiveIntegerField(default=0)
    updated_count = models.PositiveIntegerField(default=0)
    skipped_count = models.PositiveIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ("-started_at",)
        verbose_name = "Import job log"
        verbose_name_plural = "Import job logs"

    def __str__(self) -> str:
        started = self.started_at.strftime("%Y-%m-%d %H:%M:%S")
        return f"{self.sheet_name} import at {started} ({self.status})"


class Cart(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CONVERTED = "converted", "Converted"

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self) -> str:
        return f"Cart {self.uuid}"


class CartItem(models.Model):
    cart = models.ForeignKey(
        Cart,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="cart_items",
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    class Meta:
        ordering = ("id",)
        constraints = [
            models.UniqueConstraint(
                fields=("cart", "product"),
                name="uniq_cart_item_product",
            )
        ]

    def __str__(self) -> str:
        return f"{self.cart} -> {self.product} x {self.quantity}"


class Order(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "New"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        CANCELED = "canceled", "Canceled"

    uuid = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    cart = models.ForeignKey(
        Cart,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.NEW,
    )
    customer_name = models.CharField(max_length=255)
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=32)
    comment = models.TextField(blank=True)
    config_json = models.JSONField(default=dict, blank=True)
    total_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self) -> str:
        return f"Order {self.uuid}"


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_items",
    )
    sku = models.CharField(max_length=64)
    name = models.CharField(max_length=255)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    quantity = models.PositiveIntegerField(
        default=1,
        validators=[MinValueValidator(1)],
    )

    class Meta:
        ordering = ("id",)

    def __str__(self) -> str:
        return f"{self.order} -> {self.sku} x {self.quantity}"


class Page(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("title",)

    def __str__(self) -> str:
        return self.title


class PageBlock(models.Model):
    class Type(models.TextChoices):
        TEXT = "text", "Text"
        HTML = "html", "HTML"
        HERO = "hero", "Hero"

    page = models.ForeignKey(
        Page,
        on_delete=models.CASCADE,
        related_name="blocks",
    )
    title = models.CharField(max_length=255, blank=True)
    type = models.CharField(
        max_length=20,
        choices=Type.choices,
        default=Type.TEXT,
    )
    content = models.TextField()
    sort_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("page", "sort_order", "id")

    def __str__(self) -> str:
        label = self.title or self.get_type_display()
        return f"{self.page} -> {label}"
