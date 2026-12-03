import json
from functools import wraps

from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.db import IntegrityError, connection, transaction
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from . import cart
from .forms import CartForm, FeedbackForm, LoginForm, ProfileForm, RegisterForm, SearchForm
from .models import Category, Feedback, Product, User, UserAction
from .signals import log_action

CONSENT_VERSION = "2026-11-29"
HISTORY_LIMIT = 5


def api(methods, *, auth=False):
    def decorator(view):
        @never_cache
        @wraps(view)
        def guarded(request, *args, **kwargs):
            if request.method not in methods:
                response = JsonResponse({"error": "Метод не поддерживается."}, status=405)
                response["Allow"] = ", ".join(methods)
                return response
            if auth and not request.user.is_authenticated:
                return JsonResponse({"error": "Сначала войди в личный кабинет."}, status=401)
            return view(request, *args, **kwargs)
        return guarded
    return decorator


def payload(request):
    if request.content_type != "application/json":
        raise ValueError("Запрос должен содержать JSON.")
    try:
        data = json.loads(request.body)
    except (UnicodeError, ValueError):
        raise ValueError("Не удалось прочитать JSON.") from None
    if not isinstance(data, dict):
        raise ValueError("В запросе ожидался объект JSON.")
    return data


def bind(request, form_class, *, args=(), **kwargs):
    try:
        data = payload(request)
    except ValueError as exc:
        return None, JsonResponse({"error": str(exc)}, status=400)
    if any(isinstance(value, (dict, list)) for value in data.values()):
        return None, JsonResponse({"error": "Поля формы должны содержать простые значения."}, status=400)
    form = form_class(*args, data=data, **kwargs)
    if not form.is_valid():
        return None, invalid_form(form)
    return form, None


def invalid_form(form):
    return JsonResponse({"errors": form.errors.get_json_data()}, status=400)


def duplicate_email():
    return JsonResponse({"errors": {"email": [{"message": "Эта почта уже используется."}]}}, status=400)


def profile_data(user):
    return {
        "id": user.pk, "name": user.name, "email": user.email, "role": user.role,
        "created_at": user.created_at.isoformat(),
        "last_login": user.last_login.isoformat() if user.last_login else None,
    }


def tour_data(tour):
    return {
        "id": tour.pk, "name": tour.name, "category": tour.category.name,
        "short_description": tour.short_description, "price": str(tour.price),
        "image": tour.image.url if tour.image else "", "url": tour.get_absolute_url(),
    }


def feedback_data(item):
    return {
        "id": item.pk, "subject": item.subject, "message": item.message, "rating": item.rating,
        "status": item.status, "status_label": item.get_status_display(),
        "created_at": item.created_at.isoformat(),
    }


def order_data(order):
    return {
        "id": order.pk, "total": str(order.total), "created_at": order.created_at.isoformat(),
        "items": [
            {"name": item.product_name, "quantity": item.quantity, "unit_price": str(item.unit_price)}
            for item in order.items.all()
        ],
    }


def remember(request, key, value):
    previous = request.session.get(key, [])
    request.session[key] = [value, *(old for old in previous if old != value)][:HISTORY_LIMIT]


def tours_queryset():
    return Product.objects.filter(available=True).select_related("category", "manufacturer")


@require_GET
def home(request):
    available = list(tours_queryset()[:9])
    return render(request, "agency/home.html", {"tours": available, "slides": available[:3]})


@require_GET
def catalog(request):
    categories = Category.objects.filter(products__available=True).distinct()
    category = request.GET.get("category", "")[:100]
    queryset = tours_queryset()
    if category:
        queryset = queryset.filter(category__alias=category)
    return render(request, "agency/catalog.html", {
        "tours": queryset, "categories": categories, "selected_category": category,
    })


@require_GET
def tour_detail(request, alias):
    tour = get_object_or_404(tours_queryset().prefetch_related("properties", "images"), alias=alias)
    remember(request, "last_viewed", tour.pk)
    return render(request, "agency/tour.html", {"tour": tour})


@require_GET
def search_page(request):
    return render(request, "agency/search.html", {"query": request.GET.get("q", "")[:101]})


@require_GET
@never_cache
def auth_page(request, mode):
    if request.user.is_authenticated:
        return redirect("account")
    return render(request, "agency/auth.html", {
        "mode": mode, "registered": request.GET.get("registered") == "1",
    })


@require_GET
@login_required
@never_cache
def account(request):
    return render(request, "agency/account.html")


@require_GET
def cart_page(request):
    return render(request, "agency/cart.html")


@require_GET
def privacy(request, download=False):
    response = render(request, "agency/privacy.html", {"version": CONSENT_VERSION})
    if download:
        response["Content-Disposition"] = content_disposition_header(True, "TravelDash-privacy.html")
    return response


@require_GET
def consent(request):
    return render(request, "agency/consent.html", {"version": CONSENT_VERSION})


@api(("GET",))
def api_health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        cursor.fetchone()
    return JsonResponse({"status": "ok", "database": "PostgreSQL"})


@api(("POST",))
def api_register(request):
    form, error = bind(request, RegisterForm)
    if error is not None:
        return error
    data = form.cleaned_data
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                name=data["name"], email=data["email"], password=data["password"],
                consent_at=timezone.now(), consent_version=CONSENT_VERSION,
            )
    except IntegrityError:
        return duplicate_email()
    return JsonResponse({"profile": profile_data(user), "redirect": reverse("login") + "?registered=1"}, status=201)


@api(("POST",))
def api_login(request):
    if request.user.is_authenticated:
        return JsonResponse({"error": "Выйди из текущей учётной записи перед входом."}, status=409)
    form, error = bind(request, LoginForm)
    if error is not None:
        return error
    user = authenticate(request, **form.cleaned_data)
    if user is None:
        return JsonResponse({"error": "Неверная почта или пароль."}, status=401)
    guest = cart.cart_map(request)
    with transaction.atomic():
        login(request, user)
        quantities = cart.merge_guest_cart(user, guest)
    cart.remember_cart(request, quantities)
    return JsonResponse({"profile": profile_data(user), "redirect": reverse("account")})


@api(("POST",), auth=True)
def api_logout(request):
    logout(request)
    return JsonResponse({"redirect": reverse("home")})


@api(("GET", "PUT"), auth=True)
def api_profile(request):
    if request.method == "PUT":
        form, error = bind(request, ProfileForm, user=request.user)
        if error is not None:
            return error
        try:
            with transaction.atomic():
                request.user.name = form.cleaned_data["name"]
                request.user.email = form.cleaned_data["email"]
                request.user.save(update_fields=["name", "email"])
                log_action(request, UserAction.Kind.PROFILE)
        except IntegrityError:
            return duplicate_email()
    return JsonResponse({"profile": profile_data(request.user)})


@api(("POST",), auth=True)
def api_password(request):
    form, error = bind(request, PasswordChangeForm, args=(request.user,))
    if error is not None:
        return error
    with transaction.atomic():
        user = form.save()
        update_session_auth_hash(request, user)
        log_action(request, UserAction.Kind.PASSWORD)
    return JsonResponse({"message": "Пароль изменён."})


@api(("GET", "POST"), auth=True)
def api_feedback(request):
    if request.method == "GET":
        return JsonResponse({"items": [feedback_data(item) for item in request.user.feedback.all()[:50]]})
    form, error = bind(request, FeedbackForm)
    if error is not None:
        return error
    with transaction.atomic():
        item = Feedback.objects.create(user=request.user, **form.cleaned_data)
        log_action(request, UserAction.Kind.FEEDBACK)
    return JsonResponse({"item": feedback_data(item)}, status=201)


@api(("GET",))
def api_search(request):
    form = SearchForm({"query": request.GET.get("q", "")})
    if not form.is_valid():
        return invalid_form(form)
    query = form.cleaned_data["query"]
    remember(request, "search_history", query)
    found = tours_queryset().filter(
        Q(name__icontains=query) | Q(short_description__icontains=query) | Q(description__icontains=query)
    ).order_by("name")[:50]
    return JsonResponse({"query": query, "items": [tour_data(tour) for tour in found]})


@api(("GET",), auth=True)
def api_actions(request):
    return JsonResponse({"items": [
        {"action": a.action, "label": a.get_action_display(), "page": a.page, "created_at": a.created_at.isoformat()}
        for a in request.user.actions.all()[:10]
    ]})


@api(("GET",))
def api_session(request):
    viewed = request.session.get("last_viewed", [])
    products = tours_queryset().in_bulk(viewed)
    return JsonResponse({
        "last_viewed": [tour_data(products[pk]) for pk in viewed if pk in products],
        "search_history": request.session.get("search_history", []),
    })


@api(("GET", "POST", "PUT"))
def api_cart(request):
    if request.method != "GET":
        form, error = bind(request, CartForm)
        if error is not None:
            return error
        add = request.method == "POST"
        if add and not form.cleaned_data["quantity"]:
            return JsonResponse({"error": "Выбери хотя бы одного туриста."}, status=400)
        try:
            cart.set_quantity(request, form.cleaned_data["product_id"], form.cleaned_data["quantity"], increment=add)
        except cart.CartError as exc:
            return JsonResponse({"error": str(exc)}, status=400)
    return JsonResponse(cart.describe_cart(request))


@api(("POST",))
def api_restore_cart(request):
    if request.user.is_authenticated or "cart" in request.session:
        return JsonResponse(cart.describe_cart(request))
    try:
        rows = payload(request).get("items")
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    if not isinstance(rows, list) or len(rows) > 50:
        return JsonResponse({"error": "Некорректные данные корзины."}, status=400)
    items = {}
    for row in rows:
        if not isinstance(row, dict):
            return JsonResponse({"error": "Некорректная позиция корзины."}, status=400)
        form = CartForm(row)
        if not form.is_valid():
            return invalid_form(form)
        if form.cleaned_data["quantity"]:
            items[form.cleaned_data["product_id"]] = form.cleaned_data["quantity"]
    available = Product.objects.filter(pk__in=items, available=True).values_list("id", flat=True)
    cart.remember_cart(request, {pk: items[pk] for pk in available})
    return JsonResponse(cart.describe_cart(request))


@api(("GET", "POST"), auth=True)
def api_orders(request):
    if request.method == "GET":
        return JsonResponse({"items": [
            order_data(order) for order in request.user.orders.prefetch_related("items")[:30]
        ]})
    try:
        with transaction.atomic():
            order = cart.place_order(request.user)
            log_action(request, UserAction.Kind.ORDER)
    except cart.CartError as exc:
        return JsonResponse({"error": str(exc)}, status=400)
    cart.remember_cart(request, {})
    return JsonResponse({"order": order_data(order), "cart": cart.describe_cart(request)}, status=201)
