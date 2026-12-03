from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import Category, Feedback, Manufacturer, Order, OrderItem, Product, ProductImage, ProductProperty, User, UserAction


class AgencyUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "name")


class AgencyUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    form = AgencyUserChangeForm
    add_form = AgencyUserCreationForm
    list_display = ("email", "name", "role", "is_active", "created_at", "last_login")
    list_filter = ("role", "is_active")
    search_fields = ("email", "name")
    ordering = ("email",)
    readonly_fields = ("created_at", "last_login", "consent_at", "consent_version")
    fieldsets = (
        (None, {"fields": ("email", "name", "password")}),
        ("Доступ", {"fields": ("role", "is_active", "is_superuser", "groups", "user_permissions")}),
        ("Даты", {"fields": ("created_at", "last_login", "consent_at", "consent_version")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "name", "password1", "password2")}),
    )

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_add_permission(self, request):
        return request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


class ProductPropertyInline(admin.TabularInline):
    model = ProductProperty
    extra = 0


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "manufacturer", "price", "available")
    list_filter = ("available", "category", "manufacturer")
    list_editable = ("available",)
    list_select_related = ("category", "manufacturer")
    search_fields = ("name", "short_description", "description")
    ordering = ("name",)
    prepopulated_fields = {"alias": ("name",)}
    inlines = (ProductPropertyInline, ProductImageInline)


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {"alias": ("name",)}
    list_display = ("name", "alias")


admin.site.register(Manufacturer)


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("subject", "user", "rating", "status", "created_at")
    list_filter = ("status", "rating")
    list_editable = ("status",)
    list_select_related = ("user",)
    search_fields = ("subject", "message", "user__email")
    readonly_fields = ("user", "subject", "message", "rating", "created_at")

    def has_add_permission(self, request):
        return False


@admin.register(UserAction)
class UserActionAdmin(admin.ModelAdmin):
    list_display = ("user", "action", "page", "created_at")
    list_filter = ("action",)
    list_select_related = ("user",)
    search_fields = ("user__email", "page")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    readonly_fields = ("product", "product_name", "unit_price", "quantity")
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "total", "created_at")
    list_select_related = ("user",)
    search_fields = ("user__email",)
    inlines = (OrderItemInline,)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
