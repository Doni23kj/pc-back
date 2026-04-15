from decimal import Decimal

from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Cart, CartItem, Category, Order, OrderItem, Page, PageBlock, Product


class CatalogAPITestCase(APITestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Processors", slug="processors")

        self.cpu = Product.objects.create(
            sku="CPU-TEST-7600",
            name="AMD Ryzen 5 7600",
            price=Decimal("22990.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "Socket": "AM5",
                "RAM Type": "DDR5",
                "power_draw": 65,
            },
        )
        self.motherboard = Product.objects.create(
            sku="MB-TEST-B650",
            name="ASUS B650M",
            price=Decimal("18990.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "Socket": "AM5",
                "RAM Type": "DDR5",
            },
        )
        self.ram = Product.objects.create(
            sku="RAM-TEST-DDR5",
            name="Kingston Fury 32GB DDR5",
            price=Decimal("12490.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "RAM Type": "DDR5",
            },
        )
        self.gpu = Product.objects.create(
            sku="GPU-TEST-4070S",
            name="RTX 4070 SUPER",
            price=Decimal("71990.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "power_draw": 220,
            },
        )
        self.psu = Product.objects.create(
            sku="PSU-TEST-750",
            name="Corsair RM750e",
            price=Decimal("10990.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "PSU Wattage": 750,
            },
        )
        self.incompatible_ram = Product.objects.create(
            sku="RAM-TEST-DDR4",
            name="Corsair Vengeance 32GB DDR4",
            price=Decimal("8990.00"),
            product_type=Product.ProductType.COMPONENT,
            specs={
                "RAM Type": "DDR4",
            },
        )
        self.ready_pc = Product.objects.create(
            sku="PC-TEST-READY",
            name="Ready PC Demo",
            price=Decimal("149990.00"),
            product_type=Product.ProductType.READY_PC,
            specs={
                "Socket": "AM5",
                "RAM Type": "DDR5",
                "Warranty": "24 months",
            },
        )

        self.page = Page.objects.create(title="Home", slug="home", is_published=True)
        PageBlock.objects.create(
            page=self.page,
            title="Hero",
            type=PageBlock.Type.HERO,
            content="Demo hero content",
            sort_order=10,
        )
        PageBlock.objects.create(
            page=self.page,
            title="Benefits",
            type=PageBlock.Type.TEXT,
            content="Demo benefits content",
            sort_order=20,
        )

        self.cart = Cart.objects.create()
        CartItem.objects.create(cart=self.cart, product=self.cpu, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.motherboard, quantity=1)

        self.order = Order.objects.create(
            cart=None,
            customer_name="Test User",
            customer_email="test@example.com",
            customer_phone="+996700000001",
            comment="Existing order",
            config_json={"selected_skus": [self.ready_pc.sku]},
            total_amount=Decimal("149990.00"),
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.ready_pc,
            sku=self.ready_pc.sku,
            name=self.ready_pc.name,
            price=self.ready_pc.price,
            quantity=1,
        )

    def test_category_list_endpoint(self):
        response = self.client.get(reverse("category-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["slug"], self.category.slug)

    def test_category_detail_endpoint(self):
        response = self.client.get(
            reverse("category-detail", kwargs={"slug": self.category.slug})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["name"], self.category.name)

    def test_product_list_endpoint(self):
        response = self.client.get(reverse("product-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], Product.objects.count())

    def test_product_filter_endpoint(self):
        response = self.client.get(
            reverse("product-list"),
            {"product_type": Product.ProductType.READY_PC},
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(
            response.data["results"][0]["product_type"],
            Product.ProductType.READY_PC,
        )

    def test_configurator_check_endpoint(self):
        response = self.client.post(
            reverse("configurator-check"),
            {
                "skus": [
                    self.cpu.sku,
                    self.motherboard.sku,
                    self.ram.sku,
                    self.gpu.sku,
                    self.psu.sku,
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data["is_compatible"])
        self.assertEqual(response.data["status"], "compatible")
        self.assertEqual(response.data["errors"], [])

    def test_cart_create_endpoint(self):
        response = self.client.post(
            reverse("cart-list"),
            {
                "items": [
                    {"sku": self.cpu.sku, "quantity": 1},
                    {"sku": self.ram.sku, "quantity": 2},
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["status"], Cart.Status.ACTIVE)
        self.assertEqual(len(response.data["items"]), 2)

    def test_cart_retrieve_endpoint(self):
        response = self.client.get(
            reverse("cart-detail", kwargs={"uuid": str(self.cart.uuid)})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(str(response.data["uuid"]), str(self.cart.uuid))
        self.assertEqual(len(response.data["items"]), 2)

    def test_cart_update_endpoint(self):
        response = self.client.put(
            reverse("cart-detail", kwargs={"uuid": str(self.cart.uuid)}),
            {
                "items": [
                    {"sku": self.cpu.sku, "quantity": 1},
                    {"sku": self.ram.sku, "quantity": 1},
                    {"sku": self.psu.sku, "quantity": 1},
                ]
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["items"]), 3)
        self.assertEqual(
            {item["product"]["sku"] for item in response.data["items"]},
            {self.cpu.sku, self.ram.sku, self.psu.sku},
        )

    def test_order_create_endpoint(self):
        response = self.client.post(
            reverse("order-list"),
            {
                "cart_uuid": str(self.cart.uuid),
                "customer_name": "Alina Ismailova",
                "customer_email": "alina@example.com",
                "customer_phone": "+996700123456",
                "comment": "Please call before delivery",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["customer_email"], "alina@example.com")
        self.assertEqual(len(response.data["items"]), 2)
        self.cart.refresh_from_db()
        self.assertEqual(self.cart.status, Cart.Status.CONVERTED)

    def test_order_retrieve_endpoint(self):
        response = self.client.get(
            reverse("order-detail", kwargs={"uuid": str(self.order.uuid)})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(str(response.data["uuid"]), str(self.order.uuid))
        self.assertEqual(len(response.data["items"]), 1)

    def test_page_detail_endpoint(self):
        response = self.client.get(
            reverse("page-detail", kwargs={"slug": self.page.slug})
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["slug"], self.page.slug)
        self.assertEqual(len(response.data["blocks"]), 2)
