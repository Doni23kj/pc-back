import json
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction
from django.utils import timezone
from google.oauth2 import service_account
from googleapiclient.discovery import build

from .models import Cart, CartItem, ImportJobLog, Order, OrderItem, Product

GOOGLE_SHEETS_READONLY_SCOPE = "https://www.googleapis.com/auth/spreadsheets.readonly"

SKU_HEADER_ALIASES = {"sku", "артикул", "код товара", "product sku"}
NAME_HEADER_ALIASES = {"name", "название", "товар", "product name"}
PRICE_HEADER_ALIASES = {"price", "цена", "стоимость"}
RESERVED_HEADER_ALIASES = {
    "product_type",
    "type",
    "тип",
    "тип товара",
}

SOCKET_KEYS = {"socket", "cpu_socket", "socket_type"}
RAM_TYPE_KEYS = {"ram_type", "memory_type", "ddr", "type_of_memory"}
PSU_WATTAGE_KEYS = {
    "psu_wattage",
    "wattage",
    "power_supply_wattage",
    "power_supply_power",
    "psu_power",
}
POWER_DRAW_KEYS = {
    "tdp",
    "power_draw",
    "power_consumption",
    "recommended_power",
    "max_power_draw",
    "gpu_power",
    "cpu_power",
}


@dataclass
class SheetPayload:
    headers: list[str]
    rows: list[list[str]]


class GoogleSheetsImportError(Exception):
    pass


def normalize_header(value: str) -> str:
    value = (value or "").strip().lower()
    return re.sub(r"\s+", " ", value)


def normalize_spec_key(value: str) -> str:
    value = (value or "").strip().lower()
    value = re.sub(r"[^a-z0-9а-я]+", "_", value)
    return value.strip("_")


def get_row_value(row: list[str], index: int) -> str:
    if index >= len(row):
        return ""
    return str(row[index]).strip()


def parse_decimal_value(raw_value: str, *, allow_empty: bool = False) -> Decimal | None:
    normalized = (
        (raw_value or "")
        .replace("\u00a0", "")
        .replace(" ", "")
        .replace(",", ".")
        .replace("сом", "")
        .replace("₽", "")
        .replace("$", "")
        .replace("w", "")
    )
    normalized = re.sub(r"[^0-9.\-]", "", normalized)

    if not normalized:
        if allow_empty:
            return None
        raise InvalidOperation

    return Decimal(normalized)


def parse_price(raw_value: str, row_number: int) -> Decimal:
    try:
        price = parse_decimal_value(raw_value)
    except InvalidOperation as exc:
        raise GoogleSheetsImportError(
            f"Row {row_number}: invalid price value '{raw_value}'."
        ) from exc

    if price is None:
        raise GoogleSheetsImportError(f"Row {row_number}: price is required.")

    return price


def parse_spec_value(raw_value: str) -> Any:
    value = (raw_value or "").strip()

    if not value:
        return None

    if value.startswith("{") or value.startswith("["):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass

    lowered = value.lower()
    if lowered in {"true", "yes", "y", "да"}:
        return True
    if lowered in {"false", "no", "n", "нет"}:
        return False

    if re.fullmatch(r"-?\d+", value):
        return int(value)

    if re.fullmatch(r"-?\d+[.,]\d+", value):
        return float(value.replace(",", "."))

    return value


def extract_wattage(value: Any) -> int | None:
    if value in (None, ""):
        return None

    if isinstance(value, bool):
        return None

    if isinstance(value, int | float):
        return int(value)

    if isinstance(value, Decimal):
        return int(value)

    try:
        parsed = parse_decimal_value(str(value), allow_empty=True)
    except InvalidOperation:
        return None

    if parsed is None:
        return None

    return int(parsed)


def normalize_string_value(value: Any) -> str | None:
    if value in (None, ""):
        return None

    if isinstance(value, (dict, list)):
        return None

    normalized = str(value).strip()
    return normalized or None


def get_normalized_specs(product: Product) -> dict[str, Any]:
    return {
        normalize_spec_key(key): value
        for key, value in (product.specs or {}).items()
        if str(key).strip()
    }


def find_first_spec_value(specs: dict[str, Any], candidate_keys: set[str]) -> Any:
    for candidate in candidate_keys:
        if candidate in specs:
            return specs[candidate]

    for key, value in specs.items():
        if any(candidate in key for candidate in candidate_keys):
            return value
    return None


def is_psu_product(product: Product, specs: dict[str, Any]) -> bool:
    if find_first_spec_value(specs, PSU_WATTAGE_KEYS) is not None:
        return True

    name = product.name.lower()
    return any(marker in name for marker in ("psu", "power supply", "блок питания"))


class GoogleSheetsProductImporter:
    def __init__(self, *, sheet_range: str, product_type: str) -> None:
        self.credentials_path = Path(settings.GOOGLE_SERVICE_ACCOUNT_FILE)
        self.spreadsheet_id = settings.GOOGLE_SHEETS_SPREADSHEET_ID
        self.sheet_range = sheet_range
        self.sheet_name = self.sheet_range.split("!", 1)[0]
        self.product_type = product_type

    def run(self, triggered_by=None) -> ImportJobLog:
        job_log = ImportJobLog.objects.create(
            triggered_by=triggered_by,
            status=ImportJobLog.Status.RUNNING,
            spreadsheet_id=self.spreadsheet_id or "",
            sheet_name=self.sheet_name,
            sheet_range=self.sheet_range,
        )

        processed_rows = 0
        created_count = 0
        updated_count = 0
        skipped_count = 0

        try:
            payload = self.fetch_sheet_payload()
            header_map = self.build_header_map(payload.headers)
            reserved_indices = set(header_map.values()) | self.get_reserved_indices(
                payload.headers
            )

            with transaction.atomic():
                for row_number, row in enumerate(payload.rows, start=2):
                    if not any(str(cell).strip() for cell in row):
                        skipped_count += 1
                        continue

                    sku = get_row_value(row, header_map["sku"])
                    if not sku:
                        skipped_count += 1
                        continue

                    name = get_row_value(row, header_map["name"])
                    if not name:
                        raise GoogleSheetsImportError(
                            f"Row {row_number}: name is required for SKU '{sku}'."
                        )

                    price = parse_price(
                        get_row_value(row, header_map["price"]),
                        row_number=row_number,
                    )
                    specs = self.build_specs(
                        row=row,
                        headers=payload.headers,
                        reserved_indices=reserved_indices,
                    )

                    _, created = Product.objects.update_or_create(
                        sku=sku,
                        defaults={
                            "name": name,
                            "price": price,
                            "product_type": self.product_type,
                            "specs": specs,
                        },
                    )

                    processed_rows += 1
                    if created:
                        created_count += 1
                    else:
                        updated_count += 1

            job_log.status = ImportJobLog.Status.SUCCESS
            job_log.error_message = ""
        except Exception as exc:
            job_log.status = ImportJobLog.Status.FAILED
            job_log.error_message = str(exc)
        finally:
            job_log.processed_rows = processed_rows
            job_log.created_count = created_count
            job_log.updated_count = updated_count
            job_log.skipped_count = skipped_count
            job_log.finished_at = timezone.now()
            job_log.save(
                update_fields=[
                    "status",
                    "error_message",
                    "processed_rows",
                    "created_count",
                    "updated_count",
                    "skipped_count",
                    "finished_at",
                ]
            )

        return job_log

    def fetch_sheet_payload(self) -> SheetPayload:
        self.validate_settings()

        credentials = service_account.Credentials.from_service_account_file(
            self.credentials_path,
            scopes=[GOOGLE_SHEETS_READONLY_SCOPE],
        )
        service = build(
            "sheets",
            "v4",
            credentials=credentials,
            cache_discovery=False,
        )
        response = (
            service.spreadsheets()
            .values()
            .get(
                spreadsheetId=self.spreadsheet_id,
                range=self.sheet_range,
            )
            .execute()
        )
        values = response.get("values", [])

        if not values:
            raise GoogleSheetsImportError(
                f"The Google Sheet returned no rows for '{self.sheet_name}'."
            )

        headers = [str(cell).strip() for cell in values[0]]
        rows = values[1:]

        if not headers:
            raise GoogleSheetsImportError(f"The '{self.sheet_name}' header row is empty.")

        return SheetPayload(headers=headers, rows=rows)

    def validate_settings(self) -> None:
        if not self.spreadsheet_id:
            raise ImproperlyConfigured(
                "GOOGLE_SHEETS_SPREADSHEET_ID is not configured."
            )

        if not self.credentials_path.exists():
            raise ImproperlyConfigured(
                f"Google credentials file was not found at {self.credentials_path}."
            )

    def build_header_map(self, headers: list[str]) -> dict[str, int]:
        normalized_to_index = {
            normalize_header(header): index for index, header in enumerate(headers)
        }

        return {
            "sku": self.find_required_column(normalized_to_index, SKU_HEADER_ALIASES, "sku"),
            "name": self.find_required_column(
                normalized_to_index, NAME_HEADER_ALIASES, "name"
            ),
            "price": self.find_required_column(
                normalized_to_index, PRICE_HEADER_ALIASES, "price"
            ),
        }

    def find_required_column(
        self,
        normalized_to_index: dict[str, int],
        aliases: set[str],
        label: str,
    ) -> int:
        for alias in aliases:
            normalized_alias = normalize_header(alias)
            if normalized_alias in normalized_to_index:
                return normalized_to_index[normalized_alias]

        available = ", ".join(normalized_to_index.keys())
        raise GoogleSheetsImportError(
            f"Required column '{label}' was not found. Available headers: {available}"
        )

    def get_reserved_indices(self, headers: list[str]) -> set[int]:
        reserved = set()

        for index, header in enumerate(headers):
            if normalize_header(header) in RESERVED_HEADER_ALIASES:
                reserved.add(index)

        return reserved

    def build_specs(
        self,
        *,
        row: list[str],
        headers: list[str],
        reserved_indices: set[int],
    ) -> dict[str, Any]:
        specs: dict[str, Any] = {}

        for index, header in enumerate(headers):
            header = str(header).strip()
            if not header or index in reserved_indices:
                continue

            raw_value = get_row_value(row, index)
            parsed_value = parse_spec_value(raw_value)

            if parsed_value is None:
                continue

            specs[header] = parsed_value

        return specs


def run_components_sheet_sync(*, triggered_by=None) -> ImportJobLog:
    importer = GoogleSheetsProductImporter(
        sheet_range=settings.GOOGLE_SHEETS_COMPONENTS_RANGE,
        product_type=Product.ProductType.COMPONENT,
    )
    return importer.run(triggered_by=triggered_by)


def run_ready_pcs_sheet_sync(*, triggered_by=None) -> ImportJobLog:
    importer = GoogleSheetsProductImporter(
        sheet_range=settings.GOOGLE_SHEETS_READY_PCS_RANGE,
        product_type=Product.ProductType.READY_PC,
    )
    return importer.run(triggered_by=triggered_by)


def check_compatibility(sku_list: list[str]) -> dict[str, Any]:
    cleaned_skus = [sku.strip() for sku in sku_list if sku and sku.strip()]
    products = list(Product.objects.filter(sku__in=cleaned_skus))
    found_by_sku = {product.sku: product for product in products}
    missing_skus = sorted(set(cleaned_skus) - set(found_by_sku.keys()))

    issues: list[str] = []
    warnings: list[str] = []
    socket_map: dict[str, list[str]] = {}
    ram_map: dict[str, list[str]] = {}
    psu_capacity = 0
    power_requirement = 0

    for product in products:
        specs = get_normalized_specs(product)

        socket_value = normalize_string_value(find_first_spec_value(specs, SOCKET_KEYS))
        if socket_value:
            socket_map.setdefault(socket_value, []).append(product.sku)

        ram_value = normalize_string_value(find_first_spec_value(specs, RAM_TYPE_KEYS))
        if ram_value:
            ram_map.setdefault(ram_value, []).append(product.sku)

        if is_psu_product(product, specs):
            psu_capacity = max(
                psu_capacity,
                extract_wattage(find_first_spec_value(specs, PSU_WATTAGE_KEYS)) or 0,
            )
            continue

        for key in POWER_DRAW_KEYS:
            wattage = extract_wattage(find_first_spec_value(specs, {key}))
            if wattage:
                power_requirement += wattage
                break

    if missing_skus:
        issues.append(f"Products not found for SKU: {', '.join(missing_skus)}.")

    if len(socket_map) > 1:
        formatted = ", ".join(
            f"{socket} ({', '.join(sorted(values))})"
            for socket, values in sorted(socket_map.items())
        )
        issues.append(f"Socket mismatch detected: {formatted}.")

    if len(ram_map) > 1:
        formatted = ", ".join(
            f"{ram_type} ({', '.join(sorted(values))})"
            for ram_type, values in sorted(ram_map.items())
        )
        issues.append(f"RAM type mismatch detected: {formatted}.")

    required_psu = math.ceil(power_requirement * 1.2) if power_requirement else 0
    if required_psu and psu_capacity:
        if psu_capacity < required_psu:
            issues.append(
                f"PSU capacity is insufficient: {psu_capacity}W available, "
                f"at least {required_psu}W recommended."
            )
    elif required_psu and not psu_capacity:
        warnings.append(
            f"No PSU found among selected SKUs. At least {required_psu}W is recommended."
        )

    return {
        "status": "compatible" if len(issues) == 0 else "incompatible",
        "is_compatible": len(issues) == 0,
        "errors": issues,
        "warnings": warnings,
        "checks": {
            "socket": {
                "is_compatible": len(socket_map) <= 1,
                "values": socket_map,
            },
            "ram_type": {
                "is_compatible": len(ram_map) <= 1,
                "values": ram_map,
            },
            "psu": {
                "is_compatible": not required_psu or not psu_capacity or psu_capacity >= required_psu,
                "required_wattage": required_psu,
                "available_wattage": psu_capacity,
            },
        },
        "resolved_products": [
            {
                "sku": product.sku,
                "name": product.name,
                "product_type": product.product_type,
            }
            for product in sorted(products, key=lambda item: item.sku)
        ],
    }


def check_configuration_compatibility(skus: list[str]) -> dict[str, Any]:
    return check_compatibility(skus)


@transaction.atomic
def sync_cart_items(*, cart: Cart, items: list[dict[str, Any]]) -> Cart:
    if cart.status != Cart.Status.ACTIVE:
        raise ValidationError("Only active carts can be modified.")

    submitted_product_ids = set()

    for item in items:
        product = item["product"]
        quantity = item["quantity"]
        submitted_product_ids.add(product.id)

        CartItem.objects.update_or_create(
            cart=cart,
            product=product,
            defaults={"quantity": quantity},
        )

    cart.items.exclude(product_id__in=submitted_product_ids).delete()
    cart.refresh_from_db()
    return cart


@transaction.atomic
def create_order_from_cart(
    *,
    cart: Cart | None,
    customer_name: str,
    customer_email: str,
    customer_phone: str,
    comment: str = "",
    config_json: dict[str, Any] | None = None,
) -> Order:
    config_json = config_json or {}
    cart_items = []
    total_amount = Decimal("0.00")

    if cart is not None:
        if cart.status != Cart.Status.ACTIVE:
            raise ValidationError("This cart has already been converted into an order.")

        cart_items = list(cart.items.select_related("product"))
        if not cart_items and not config_json:
            raise ValidationError("Cannot create an order from an empty cart.")

        total_amount = sum(
            (item.product.price * item.quantity for item in cart_items),
            start=Decimal("0.00"),
        )
    elif not config_json:
        raise ValidationError("Provide either cart data or config_json for the order.")

    order = Order.objects.create(
        cart=cart,
        customer_name=customer_name,
        customer_email=customer_email,
        customer_phone=customer_phone,
        comment=comment,
        config_json=config_json,
        total_amount=total_amount,
    )

    if cart_items:
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=item.product,
                    sku=item.product.sku,
                    name=item.product.name,
                    price=item.product.price,
                    quantity=item.quantity,
                )
                for item in cart_items
            ]
        )

    if cart is not None:
        cart.status = Cart.Status.CONVERTED
        cart.save(update_fields=["status", "updated_at"])

    return order
