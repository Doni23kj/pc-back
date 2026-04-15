from rest_framework.routers import DefaultRouter
from django.urls import path

from .views import (
    CartViewSet,
    CategoryViewSet,
    ConfiguratorCompatibilityCheckView,
    OrderViewSet,
    PageDetailView,
    ProductViewSet,
)

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="category")
router.register("products", ProductViewSet, basename="product")
router.register("carts", CartViewSet, basename="cart")
router.register("orders", OrderViewSet, basename="order")

urlpatterns = [
    path("configurator/check/", ConfiguratorCompatibilityCheckView.as_view(), name="configurator-check"),
    path("pages/<slug:slug>/", PageDetailView.as_view(), name="page-detail"),
    *router.urls,
]
