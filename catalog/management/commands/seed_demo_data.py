import uuid
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from catalog.models import (
    Brand,
    Cart,
    CartItem,
    Category,
    ComponentAlternative,
    Order,
    OrderItem,
    Page,
    PageBlock,
    Product,
    ReadyPCItem,
)


BRANDS = [
    "AMD",
    "Intel",
    "NVIDIA",
    "ASUS",
    "MSI",
    "Gigabyte",
    "Kingston",
    "Corsair",
    "DeepCool",
    "Samsung",
]


CATEGORIES = [
    ("Процессоры", "processors"),
    ("Материнские платы", "motherboards"),
    ("Оперативная память", "memory"),
    ("Видеокарты", "graphics-cards"),
    ("Блоки питания", "power-supplies"),
    ("Накопители", "storage"),
    ("Готовые ПК", "ready-pcs"),
]


COMPONENTS = [
    {
        "sku": "CPU-AMD-7600",
        "name": "AMD Ryzen 5 7600",
        "price": Decimal("22990.00"),
        "specs": {
            "Brand": "AMD",
            "Category": "CPU",
            "Socket": "AM5",
            "Cores": 6,
            "Threads": 12,
            "Base Clock": "3.8 GHz",
            "Boost Clock": "5.1 GHz",
            "RAM Type": "DDR5",
            "power_draw": 65,
        },
    },
    {
        "sku": "CPU-INTEL-14400F",
        "name": "Intel Core i5-14400F",
        "price": Decimal("21490.00"),
        "specs": {
            "Brand": "Intel",
            "Category": "CPU",
            "Socket": "LGA1700",
            "Cores": 10,
            "Threads": 16,
            "Base Clock": "2.5 GHz",
            "Boost Clock": "4.7 GHz",
            "RAM Type": "DDR4 / DDR5",
            "power_draw": 148,
        },
    },
    {
        "sku": "MB-ASUS-B650M",
        "name": "ASUS TUF Gaming B650M-Plus WiFi",
        "price": Decimal("18990.00"),
        "specs": {
            "Brand": "ASUS",
            "Category": "Motherboard",
            "Socket": "AM5",
            "RAM Type": "DDR5",
            "Chipset": "B650",
            "Form Factor": "mATX",
        },
    },
    {
        "sku": "MB-MSI-B760M",
        "name": "MSI PRO B760M-A WiFi DDR4",
        "price": Decimal("15490.00"),
        "specs": {
            "Brand": "MSI",
            "Category": "Motherboard",
            "Socket": "LGA1700",
            "RAM Type": "DDR4",
            "Chipset": "B760",
            "Form Factor": "mATX",
        },
    },
    {
        "sku": "RAM-KING-32-DDR5",
        "name": "Kingston Fury Beast 32GB DDR5-6000",
        "price": Decimal("12490.00"),
        "specs": {
            "Brand": "Kingston",
            "Category": "RAM",
            "RAM Type": "DDR5",
            "Capacity": "32 GB",
            "Frequency": "6000 MHz",
        },
    },
    {
        "sku": "RAM-CORS-32-DDR4",
        "name": "Corsair Vengeance LPX 32GB DDR4-3600",
        "price": Decimal("8990.00"),
        "specs": {
            "Brand": "Corsair",
            "Category": "RAM",
            "RAM Type": "DDR4",
            "Capacity": "32 GB",
            "Frequency": "3600 MHz",
        },
    },
    {
        "sku": "GPU-RTX-4070S",
        "name": "GeForce RTX 4070 SUPER 12GB",
        "price": Decimal("71990.00"),
        "specs": {
            "Brand": "NVIDIA",
            "Category": "GPU",
            "VRAM": "12 GB",
            "Ray Tracing": True,
            "power_draw": 220,
        },
    },
    {
        "sku": "GPU-RTX-4060",
        "name": "GeForce RTX 4060 8GB",
        "price": Decimal("38990.00"),
        "specs": {
            "Brand": "NVIDIA",
            "Category": "GPU",
            "VRAM": "8 GB",
            "Ray Tracing": True,
            "power_draw": 115,
        },
    },
    {
        "sku": "PSU-DEEPCOOL-650",
        "name": "DeepCool PF650 650W 80+ Bronze",
        "price": Decimal("6490.00"),
        "specs": {
            "Brand": "DeepCool",
            "Category": "PSU",
            "PSU Wattage": 650,
            "Efficiency": "80+ Bronze",
        },
    },
    {
        "sku": "PSU-CORSAIR-750",
        "name": "Corsair RM750e 750W 80+ Gold",
        "price": Decimal("10990.00"),
        "specs": {
            "Brand": "Corsair",
            "Category": "PSU",
            "PSU Wattage": 750,
            "Efficiency": "80+ Gold",
        },
    },
    {
        "sku": "SSD-SAMS-1TB",
        "name": "Samsung 990 EVO 1TB NVMe",
        "price": Decimal("8990.00"),
        "specs": {
            "Brand": "Samsung",
            "Category": "Storage",
            "Capacity": "1 TB",
            "Interface": "PCIe 4.0 NVMe",
            "power_draw": 6,
        },
    },
    {
        "sku": "COOL-DEEP-AK400",
        "name": "DeepCool AK400 Digital",
        "price": Decimal("4490.00"),
        "specs": {
            "Brand": "DeepCool",
            "Category": "Cooler",
            "Socket Support": ["AM5", "LGA1700"],
            "power_draw": 5,
        },
    },
    {
        "sku": "CASE-MSI-PANO100",
        "name": "MSI MAG PANO M100R",
        "price": Decimal("7990.00"),
        "specs": {
            "Brand": "MSI",
            "Category": "Case",
            "Form Factor": "mATX",
            "Color": "Black",
        },
    },
]


READY_PCS = [
    {
        "sku": "PC-STREAM-4070S",
        "name": "StreamBox RTX 4070 SUPER",
        "price": Decimal("159990.00"),
        "specs": {
            "Segment": "Streaming / Gaming",
            "Resolution": "1440p Ultra",
            "Socket": "AM5",
            "RAM Type": "DDR5",
            "Warranty": "24 months",
        },
        "components": [
            ("cpu", "CPU-AMD-7600"),
            ("motherboard", "MB-ASUS-B650M"),
            ("ram", "RAM-KING-32-DDR5"),
            ("gpu", "GPU-RTX-4070S"),
            ("psu", "PSU-CORSAIR-750"),
            ("storage", "SSD-SAMS-1TB"),
            ("cooler", "COOL-DEEP-AK400"),
            ("case", "CASE-MSI-PANO100"),
        ],
        "alternatives": [
            ("GPU-RTX-4070S", "GPU-RTX-4060"),
        ],
    },
    {
        "sku": "PC-HOME-4060",
        "name": "HomeStation RTX 4060",
        "price": Decimal("114990.00"),
        "specs": {
            "Segment": "Home / Study / Gaming",
            "Resolution": "1080p Ultra",
            "Socket": "LGA1700",
            "RAM Type": "DDR4",
            "Warranty": "24 months",
        },
        "components": [
            ("cpu", "CPU-INTEL-14400F"),
            ("motherboard", "MB-MSI-B760M"),
            ("ram", "RAM-CORS-32-DDR4"),
            ("gpu", "GPU-RTX-4060"),
            ("psu", "PSU-DEEPCOOL-650"),
            ("storage", "SSD-SAMS-1TB"),
            ("cooler", "COOL-DEEP-AK400"),
            ("case", "CASE-MSI-PANO100"),
        ],
        "alternatives": [
            ("PSU-DEEPCOOL-650", "PSU-CORSAIR-750"),
        ],
    },
]


PAGES = [
    {
        "title": "Главная",
        "slug": "home",
        "blocks": [
            {
                "title": "Первый экран",
                "type": PageBlock.Type.HERO,
                "sort_order": 10,
                "content": (
                    "Готовые игровые ПК и кастомные сборки под реальные задачи: "
                    "стриминг, работа с графикой, учеба и домашний офис."
                ),
            },
            {
                "title": "Почему мы",
                "type": PageBlock.Type.TEXT,
                "sort_order": 20,
                "content": (
                    "Мы подбираем комплектующие с проверкой совместимости, "
                    "собираем ПК на месте и заранее тестируем стабильность под нагрузкой."
                ),
            },
            {
                "title": "Подсказка по конфигуратору",
                "type": PageBlock.Type.HTML,
                "sort_order": 30,
                "content": (
                    "<p><strong>Конфигуратор</strong> проверяет сокет процессора и материнской "
                    "платы, тип памяти и запас мощности блока питания.</p>"
                ),
            },
        ],
    },
    {
        "title": "Доставка и оплата",
        "slug": "delivery",
        "blocks": [
            {
                "title": "Доставка",
                "type": PageBlock.Type.TEXT,
                "sort_order": 10,
                "content": (
                    "Доставка по Бишкеку в день готовности, по Кыргызстану — через "
                    "проверенные курьерские службы с фото- и видеоотчетом упаковки."
                ),
            },
            {
                "title": "Оплата",
                "type": PageBlock.Type.TEXT,
                "sort_order": 20,
                "content": (
                    "Доступна оплата наличными, картой и безналичным расчетом для компаний."
                ),
            },
        ],
    },
    {
        "title": "Гарантия и сервис",
        "slug": "service",
        "blocks": [
            {
                "title": "Гарантийные условия",
                "type": PageBlock.Type.TEXT,
                "sort_order": 10,
                "content": (
                    "На готовые ПК действует гарантия 24 месяца. На отдельные комплектующие "
                    "сохраняется официальная гарантия производителя."
                ),
            },
            {
                "title": "Сервис",
                "type": PageBlock.Type.TEXT,
                "sort_order": 20,
                "content": (
                    "Бесплатная первичная диагностика, помощь с апгрейдом и настройкой BIOS, "
                    "Windows, драйверов и игровых профилей."
                ),
            },
        ],
    },
]

ACTIVE_CART_UUID = uuid.UUID("11111111-1111-4111-8111-111111111111")
CONVERTED_CART_UUID = uuid.UUID("22222222-2222-4222-8222-222222222222")
ORDER_UUID = uuid.UUID("33333333-3333-4333-8333-333333333333")
CUSTOM_ORDER_UUID = uuid.UUID("44444444-4444-4444-8444-444444444444")


class Command(BaseCommand):
    help = "Seeds realistic demo data for local development and PythonAnywhere."

    @transaction.atomic
    def handle(self, *args, **options):
        self.stdout.write("Seeding demo data...")

        self._seed_brands()
        self._seed_categories()
        products = self._seed_products()
        self._seed_ready_pcs(products)
        self._seed_pages()
        self._seed_carts_and_orders(products)

        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))

    def _seed_brands(self):
        for brand_name in BRANDS:
            Brand.objects.get_or_create(name=brand_name)

    def _seed_categories(self):
        for name, slug in CATEGORIES:
            Category.objects.update_or_create(
                slug=slug,
                defaults={"name": name},
            )

    def _seed_products(self):
        products = {}

        for item in COMPONENTS:
            product, _ = Product.objects.update_or_create(
                sku=item["sku"],
                defaults={
                    "name": item["name"],
                    "price": item["price"],
                    "product_type": Product.ProductType.COMPONENT,
                    "specs": item["specs"],
                },
            )
            products[item["sku"]] = product

        for item in READY_PCS:
            product, _ = Product.objects.update_or_create(
                sku=item["sku"],
                defaults={
                    "name": item["name"],
                    "price": item["price"],
                    "product_type": Product.ProductType.READY_PC,
                    "specs": item["specs"],
                },
            )
            products[item["sku"]] = product

        return products

    def _seed_ready_pcs(self, products):
        for item in READY_PCS:
            ready_pc = products[item["sku"]]
            ReadyPCItem.objects.filter(ready_pc=ready_pc).delete()
            ComponentAlternative.objects.filter(ready_pc=ready_pc).delete()

            for component_type, component_sku in item["components"]:
                ReadyPCItem.objects.create(
                    ready_pc=ready_pc,
                    component=products[component_sku],
                    component_type=component_type,
                )

            for base_sku, alternative_sku in item["alternatives"]:
                ComponentAlternative.objects.create(
                    ready_pc=ready_pc,
                    base_component=products[base_sku],
                    alternative_component=products[alternative_sku],
                )

    def _seed_pages(self):
        for page_data in PAGES:
            page, _ = Page.objects.update_or_create(
                slug=page_data["slug"],
                defaults={
                    "title": page_data["title"],
                    "is_published": True,
                },
            )
            PageBlock.objects.filter(page=page).delete()

            for block in page_data["blocks"]:
                PageBlock.objects.create(
                    page=page,
                    title=block["title"],
                    type=block["type"],
                    content=block["content"],
                    sort_order=block["sort_order"],
                )

    def _seed_carts_and_orders(self, products):
        active_cart, _ = Cart.objects.update_or_create(
            uuid=ACTIVE_CART_UUID,
            defaults={"status": Cart.Status.ACTIVE},
        )
        CartItem.objects.update_or_create(
            cart=active_cart,
            product=products["CPU-AMD-7600"],
            defaults={"quantity": 1},
        )
        CartItem.objects.update_or_create(
            cart=active_cart,
            product=products["MB-ASUS-B650M"],
            defaults={"quantity": 1},
        )
        CartItem.objects.update_or_create(
            cart=active_cart,
            product=products["RAM-KING-32-DDR5"],
            defaults={"quantity": 1},
        )

        converted_cart, _ = Cart.objects.update_or_create(
            uuid=CONVERTED_CART_UUID,
            defaults={"status": Cart.Status.CONVERTED},
        )
        converted_items = [
            ("PC-STREAM-4070S", 1),
            ("PSU-CORSAIR-750", 1),
        ]
        for sku, quantity in converted_items:
            CartItem.objects.update_or_create(
                cart=converted_cart,
                product=products[sku],
                defaults={"quantity": quantity},
            )

        order, _ = Order.objects.update_or_create(
            uuid=ORDER_UUID,
            defaults={
                "cart": converted_cart,
                "status": Order.Status.PROCESSING,
                "customer_name": "Алина Исмаилова",
                "customer_email": "alina.ismailova@example.com",
                "customer_phone": "+996700123456",
                "comment": "Нужна тихая сборка и доставка после 18:00.",
                "config_json": {
                    "usage": ["streaming", "gaming"],
                    "target_resolution": "1440p",
                    "preferred_case_color": "black",
                },
                "total_amount": Decimal("170980.00"),
            },
        )
        OrderItem.objects.filter(order=order).delete()
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=products["PC-STREAM-4070S"],
                    sku=products["PC-STREAM-4070S"].sku,
                    name=products["PC-STREAM-4070S"].name,
                    price=products["PC-STREAM-4070S"].price,
                    quantity=1,
                ),
                OrderItem(
                    order=order,
                    product=products["PSU-CORSAIR-750"],
                    sku=products["PSU-CORSAIR-750"].sku,
                    name=products["PSU-CORSAIR-750"].name,
                    price=products["PSU-CORSAIR-750"].price,
                    quantity=1,
                ),
            ]
        )

        custom_total = sum(
            (
                products["CPU-AMD-7600"].price,
                products["MB-ASUS-B650M"].price,
                products["RAM-KING-32-DDR5"].price,
                products["GPU-RTX-4070S"].price,
                products["PSU-CORSAIR-750"].price,
                products["SSD-SAMS-1TB"].price,
            ),
            start=Decimal("0.00"),
        )

        custom_order, _ = Order.objects.update_or_create(
            uuid=CUSTOM_ORDER_UUID,
            defaults={
                "cart": None,
                "status": Order.Status.NEW,
                "customer_name": "Тимур Кадыров",
                "customer_email": "timur.kadyrov@example.com",
                "customer_phone": "+996555884422",
                "comment": "Хочу сборку для After Effects и Blender.",
                "config_json": {
                    "selected_skus": [
                        "CPU-AMD-7600",
                        "MB-ASUS-B650M",
                        "RAM-KING-32-DDR5",
                        "GPU-RTX-4070S",
                        "PSU-CORSAIR-750",
                        "SSD-SAMS-1TB",
                    ],
                    "compatibility_status": "compatible",
                    "notes": "Нужен потенциал под апгрейд до 64 ГБ RAM.",
                },
                "total_amount": custom_total,
            },
        )
        OrderItem.objects.filter(order=custom_order).delete()
