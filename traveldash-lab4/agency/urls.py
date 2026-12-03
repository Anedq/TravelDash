from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("tours/", views.catalog, name="catalog"),
    path("tours/<slug:alias>/", views.tour_detail, name="tour_detail"),
    path("search/", views.search_page, name="search"),
    path("register/", views.auth_page, {"mode": "register"}, name="register"),
    path("login/", views.auth_page, {"mode": "login"}, name="login"),
    path("account/", views.account, name="account"),
    path("cart/", views.cart_page, name="cart"),
    path("privacy/", views.privacy, name="privacy"),
    path("privacy/download/", views.privacy, {"download": True}, name="privacy_download"),
    path("consent/", views.consent, name="consent"),
    path("api/health", views.api_health, name="api_health"),
    path("api/register", views.api_register, name="api_register"),
    path("api/login", views.api_login, name="api_login"),
    path("api/logout", views.api_logout, name="api_logout"),
    path("api/profile", views.api_profile, name="api_profile"),
    path("api/password", views.api_password, name="api_password"),
    path("api/feedback", views.api_feedback, name="api_feedback"),
    path("api/search", views.api_search, name="api_search"),
    path("api/actions", views.api_actions, name="api_actions"),
    path("api/session", views.api_session, name="api_session"),
    path("api/cart", views.api_cart, name="api_cart"),
    path("api/cart/restore", views.api_restore_cart, name="api_restore_cart"),
    path("api/orders", views.api_orders, name="api_orders"),
]
