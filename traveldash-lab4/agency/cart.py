from decimal import Decimal

from django.db import transaction

from .models import MAX_TRAVELERS, CartItem, Order, OrderItem, Product, User


class CartError(ValueError):
    pass


def cart_map(request):
    if request.user.is_authenticated:
        return dict(request.user.cart_items.values_list("product_id", "quantity"))
    return {row["product_id"]: row["quantity"] for row in request.session.get("cart", [])}


def session_items(quantities):
    return [{"product_id": pk, "quantity": qty} for pk, qty in quantities.items()]


def remember_cart(request, quantities):
    request.session["cart"] = session_items(quantities)


def describe_cart(request):
    quantities = cart_map(request)
    products = Product.objects.in_bulk(quantities)
    # Remove references to deleted tours from an old guest session.
    quantities = {pk: qty for pk, qty in quantities.items() if pk in products}
    if request.user.is_authenticated or "cart" in request.session:
        snapshot = session_items(quantities)
        if request.session.get("cart") != snapshot:
            remember_cart(request, quantities)
    items = []
    total = Decimal("0.00")
    for pk, qty in quantities.items():
        product = products[pk]
        subtotal = product.price * qty
        items.append({
            "product_id": pk, "name": product.name, "url": product.get_absolute_url(),
            "price": str(product.price), "subtotal": str(subtotal), "quantity": qty,
            "available": product.available, "image": product.image.url if product.image else "",
        })
        total += subtotal
    return {
        "items": items, "total": str(total), "count": sum(quantities.values()),
        "initialized": request.user.is_authenticated or "cart" in request.session,
    }


def apply_quantity(value, current, *, increment):
    quantity = current + value if increment else value
    if quantity > MAX_TRAVELERS:
        raise CartError(f"На один тур можно выбрать до {MAX_TRAVELERS} туристов.")
    return quantity


@transaction.atomic
def set_quantity(request, product_id, value, *, increment):
    if request.user.is_authenticated:
        User.objects.select_for_update().only("id").get(pk=request.user.pk)
    quantities = cart_map(request)
    previous = quantities.get(product_id, 0)
    quantity = apply_quantity(value, previous, increment=increment)
    if quantity and not Product.objects.filter(pk=product_id, available=True).exists():
        raise CartError("Этот тур недоступен. Убери его из корзины.")
    if quantity and not previous and len(quantities) >= 50:
        raise CartError("В корзине может быть не больше 50 туров.")
    if request.user.is_authenticated:
        rows = CartItem.objects.filter(user=request.user, product_id=product_id)
        if quantity:
            rows.update_or_create(
                user=request.user, product_id=product_id, defaults={"quantity": quantity}
            )
        else:
            rows.delete()
    if quantity:
        quantities[product_id] = quantity
    else:
        quantities.pop(product_id, None)
    remember_cart(request, quantities)


@transaction.atomic
def merge_guest_cart(user, guest):
    User.objects.select_for_update().only("id").get(pk=user.pk)
    existing = dict(user.cart_items.values_list("product_id", "quantity"))
    available = Product.objects.filter(id__in=guest, available=True).values_list("id", flat=True)
    for pk in available:
        if pk not in existing and len(existing) == 50:
            break
        qty = min(MAX_TRAVELERS, existing.get(pk, 0) + guest[pk])
        CartItem.objects.update_or_create(user=user, product_id=pk, defaults={"quantity": qty})
        existing[pk] = qty
    return existing


@transaction.atomic
def place_order(user):
    User.objects.select_for_update().only("id").get(pk=user.pk)
    rows = list(user.cart_items.select_related("product").select_for_update().order_by("product_id"))
    if not rows:
        raise CartError("Корзина пуста.")
    if any(not row.product.available for row in rows):
        raise CartError("Некоторые туры больше недоступны. Убери их из корзины.")
    order = Order.objects.create(
        user=user, total=sum(row.product.price * row.quantity for row in rows)
    )
    OrderItem.objects.bulk_create([
        OrderItem(
            order=order, product=row.product, product_name=row.product.name,
            unit_price=row.product.price, quantity=row.quantity,
        )
        for row in rows
    ])
    user.cart_items.all().delete()
    return order
