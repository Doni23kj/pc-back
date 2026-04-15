from decimal import Decimal

from django.contrib import admin, messages
from django.shortcuts import redirect
from django.urls import reverse

from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action
from unfold.enums import ActionVariant

from .forms import ProductAdminForm
from .models import (
    Brand,
    Cart,
    CartItem,
    Category,
    ComponentAlternative,
    ImportJobLog,
    Order,
    OrderItem,
    Page,
    PageBlock,
    Product,
    ProductImage,
    ReadyPCItem,
)
from .services import run_components_sheet_sync, run_ready_pcs_sheet_sync


class ProductTypeQuerysetMixin:
    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "ready_pc":
            kwargs["queryset"] = Product.objects.filter(
                product_type=Product.ProductType.READY_PC
            )
        elif db_field.name in {"component", "base_component", "alternative_component"}:
            kwargs["queryset"] = Product.objects.filter(
                product_type=Product.ProductType.COMPONENT
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class ReadyPCItemInline(ProductTypeQuerysetMixin, TabularInline):
    model = ReadyPCItem
    fk_name = "ready_pc"
    extra = 0
    autocomplete_fields = ("component",)


class ComponentAlternativeInline(ProductTypeQuerysetMixin, TabularInline):
    model = ComponentAlternative
    fk_name = "ready_pc"
    extra = 0
    autocomplete_fields = ("base_component", "alternative_component")


class CartItemInline(TabularInline):
    model = CartItem
    extra = 0
    autocomplete_fields = ("product",)


class OrderItemInline(TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    autocomplete_fields = ("product",)
    readonly_fields = ("product", "sku", "name", "price", "quantity")

    def has_add_permission(self, request, obj=None):
        return False


class PageBlockInline(TabularInline):
    model = PageBlock
    extra = 0


@admin.register(Category)
class CategoryAdmin(ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(Brand)
class BrandAdmin(ModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(ModelAdmin):
    compressed_fields = False
    form = ProductAdminForm
    list_display = ("sku", "name", "product_type", "price")
    list_filter = ("product_type",)
    search_fields = ("sku", "name")
    inlines = (ReadyPCItemInline, ComponentAlternativeInline)
    fieldsets = (
        (
            None,
            {
                "fields": ("sku", "name", "price", "product_type"),
            },
        ),
        (
            "Specifications",
            {
                "fields": ("specs",),
            },
        ),
    )


@admin.register(ProductImage)
class ProductImageAdmin(ModelAdmin):
    list_display = ("id", "product")
    search_fields = ("product__sku", "product__name")
    autocomplete_fields = ("product",)


@admin.register(ReadyPCItem)
class ReadyPCItemAdmin(ProductTypeQuerysetMixin, ModelAdmin):
    list_display = ("ready_pc", "component_type", "component")
    list_filter = ("component_type",)
    search_fields = (
        "ready_pc__sku",
        "ready_pc__name",
        "component__sku",
        "component__name",
        "component_type",
    )
    autocomplete_fields = ("ready_pc", "component")


@admin.register(ComponentAlternative)
class ComponentAlternativeAdmin(ProductTypeQuerysetMixin, ModelAdmin):
    list_display = ("ready_pc", "base_component", "alternative_component")
    search_fields = (
        "ready_pc__sku",
        "ready_pc__name",
        "base_component__sku",
        "base_component__name",
        "alternative_component__sku",
        "alternative_component__name",
    )
    autocomplete_fields = ("ready_pc", "base_component", "alternative_component")


@admin.register(Cart)
class CartAdmin(ModelAdmin):
    list_display = ("uuid", "status", "items_count", "total_amount", "updated_at")
    list_filter = ("status",)
    readonly_fields = ("uuid", "status", "created_at", "updated_at")
    search_fields = ("uuid",)
    inlines = (CartItemInline,)

    def items_count(self, obj):
        return obj.items.count()

    def total_amount(self, obj):
        return sum(
            (item.product.price * item.quantity for item in obj.items.select_related("product")),
            start=Decimal("0.00"),
        )


@admin.register(Order)
class OrderAdmin(ModelAdmin):
    compressed_fields = False
    list_display = ("uuid", "status", "customer_name", "customer_phone", "total_amount", "created_at")
    list_filter = ("status",)
    search_fields = (
        "uuid",
        "customer_name",
        "customer_email",
        "customer_phone",
    )
    readonly_fields = ("uuid", "cart", "total_amount", "created_at", "updated_at")
    inlines = (OrderItemInline,)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "uuid",
                    "status",
                    "cart",
                    "customer_name",
                    "customer_email",
                    "customer_phone",
                    "comment",
                    "config_json",
                    "total_amount",
                    "created_at",
                    "updated_at",
                )
            },
        ),
    )


@admin.register(Page)
class PageAdmin(ModelAdmin):
    compressed_fields = False
    list_display = ("title", "slug", "is_published", "updated_at")
    list_filter = ("is_published",)
    search_fields = ("title", "slug")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (PageBlockInline,)


@admin.register(PageBlock)
class PageBlockAdmin(ModelAdmin):
    list_display = ("page", "title", "type", "sort_order")
    list_filter = ("type",)
    search_fields = ("page__title", "title", "content")
    autocomplete_fields = ("page",)


@admin.register(ImportJobLog)
class ImportJobLogAdmin(ModelAdmin):
    actions_list = ("run_components_sync", "run_ready_pcs_sync")
    compressed_fields = False
    list_display = (
        "started_at",
        "status",
        "sheet_name",
        "processed_rows",
        "created_count",
        "updated_count",
        "skipped_count",
        "triggered_by",
    )
    list_filter = ("status", "sheet_name")
    search_fields = ("spreadsheet_id", "sheet_range", "triggered_by__username")
    readonly_fields = (
        "triggered_by",
        "status",
        "spreadsheet_id",
        "sheet_name",
        "sheet_range",
        "processed_rows",
        "created_count",
        "updated_count",
        "skipped_count",
        "started_at",
        "finished_at",
        "error_message",
    )
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "status",
                    "triggered_by",
                    "spreadsheet_id",
                    "sheet_name",
                    "sheet_range",
                )
            },
        ),
        (
            "Counters",
            {
                "fields": (
                    "processed_rows",
                    "created_count",
                    "updated_count",
                    "skipped_count",
                )
            },
        ),
        (
            "Timing",
            {
                "fields": ("started_at", "finished_at", "error_message"),
            },
        ),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @action(
        description="Синхронизировать Components",
        permissions=["change"],
        icon="sync",
        variant=ActionVariant.PRIMARY,
    )
    def run_components_sync(self, request):
        job_log = run_components_sheet_sync(
            triggered_by=request.user if request.user.is_authenticated else None
        )
        return self._redirect_with_message(request, job_log)

    @action(
        description="Синхронизировать ReadyPCs",
        permissions=["change"],
        icon="sync",
        variant=ActionVariant.INFO,
    )
    def run_ready_pcs_sync(self, request):
        job_log = run_ready_pcs_sheet_sync(
            triggered_by=request.user if request.user.is_authenticated else None
        )
        return self._redirect_with_message(request, job_log)

    def _redirect_with_message(self, request, job_log):
        if job_log.status == ImportJobLog.Status.SUCCESS:
            self.message_user(
                request,
                (
                    f"Синхронизация {job_log.sheet_name} завершена: "
                    f"создано {job_log.created_count}, обновлено {job_log.updated_count}, "
                    f"пропущено {job_log.skipped_count}."
                ),
                level=messages.SUCCESS,
            )
        else:
            self.message_user(
                request,
                f"Синхронизация {job_log.sheet_name} завершилась ошибкой: {job_log.error_message}",
                level=messages.ERROR,
            )

        return redirect(reverse("admin:catalog_importjoblog_changelist"))
