from decimal import Decimal

from django.conf import settings
from django.contrib.sessions.models import Session
from django.db import IntegrityError, connection, transaction
from django.test import Client, SimpleTestCase, TestCase

from .cart import CartError, apply_quantity
from .forms import CartForm, FeedbackForm, SearchForm
from .models import CartItem, Category, Feedback, Manufacturer, Order, Product, ProductProperty, User, UserAction


class ValidationUnitTests(SimpleTestCase):
    """Check form and quantity rules without a database or HTTP client."""

    def test_search_trims_a_query_and_rejects_whitespace(self):
        form = SearchForm({"query": "  Босфор  "})
        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["query"], "Босфор")
        self.assertFalse(SearchForm({"query": "   "}).is_valid())

    def test_feedback_requires_a_message_and_limits_rating(self):
        good = {"subject": "Тур", "message": "Уточните время вылета.", "rating": ""}
        self.assertTrue(FeedbackForm(good).is_valid())
        self.assertIn("rating", FeedbackForm({**good, "rating": 6}).errors)
        self.assertIn("message", FeedbackForm({**good, "message": "Мало"}).errors)

    def test_cart_accepts_removal_but_rejects_out_of_range_quantity(self):
        remove = CartForm({"product_id": "1", "quantity": "0"})
        self.assertTrue(remove.is_valid())
        self.assertEqual(remove.cleaned_data["quantity"], 0)
        self.assertIn("quantity", CartForm({"product_id": 1, "quantity": 9}).errors)
        self.assertIn("product_id", CartForm({"product_id": 0, "quantity": 1}).errors)

    def test_cart_increment_respects_the_capacity(self):
        self.assertEqual(apply_quantity(1, 7, increment=True), 8)
        self.assertEqual(apply_quantity(0, 7, increment=False), 0)
        with self.assertRaises(CartError):
            apply_quantity(2, 7, increment=True)


class LabFlowTests(TestCase):
    password = "NordTrail!6742"

    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name="Греция", alias="greece")
        cls.operator = Manufacturer.objects.create(name="TravelDash")
        cls.tour = Product.objects.create(
            manufacturer=cls.operator, category=cls.category, name="Санторини",
            alias="santorini", short_description="Эгейское море",
            description="Отель и перелёт включены", price="89900.00",
        )
        for alias, name in [("bali", "Бали"), ("cappadocia", "Каппадокия")]:
            Product.objects.create(
                manufacturer=cls.operator, category=cls.category, name=name, alias=alias,
                short_description="Красивые пейзажи", description="Тур с гидом", price="64900.00",
            )
        cls.user = User.objects.create_user("demo@example.test", "Тестовый турист", cls.password)
        cls.other = User.objects.create_user("other@example.test", "Другой турист", cls.password)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get("/")

    def send(self, path, data=None, method="post"):
        token = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        return getattr(self.client, method)(
            path, data or {}, content_type="application/json", headers={"X-CSRFToken": token},
        )

    def login_api(self, password=None, email=None):
        return self.send("/api/login", {"email": email or self.user.email, "password": password or self.password})

    def session_data(self):
        key = self.client.cookies[settings.SESSION_COOKIE_NAME].value
        return Session.objects.get(session_key=key).get_decoded()

    def test_postgresql_schema_and_product_cascade(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.assertTrue({
            "products", "product_properties", "product_images", "categories",
            "users", "feedback", "user_actions", "django_session", "cart_items", "orders",
        }.issubset(connection.introspection.table_names()))
        field = User._meta.get_field("password")
        self.assertEqual(field.column, "password_hash")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Feedback.objects.create(user=self.user, subject="Оценка", message="Невалидная оценка", rating=6)
        prop = ProductProperty.objects.create(product=self.tour, property_name="Ночей", property_value="7")
        self.tour.delete()
        self.assertFalse(ProductProperty.objects.filter(pk=prop.pk).exists())

    def test_registration_and_hash(self):
        no_token = self.client.post("/api/register", {}, content_type="application/json")
        self.assertEqual(no_token.status_code, 403)
        data = {
            "name": "Иван Иванов", "email": "IVAN@example.test",
            "password": "Route.Lake7852", "confirm_password": "wrong-password", "consent": False,
        }
        response = self.send("/api/register", data)
        self.assertEqual(response.status_code, 400)
        self.assertIn("confirm_password", response.json()["errors"])
        self.assertIn("consent", response.json()["errors"])
        data.update(confirm_password=data["password"], consent=True)
        self.assertEqual(self.send("/api/register", data).status_code, 201)
        user = User.objects.get(email="ivan@example.test")
        self.assertTrue(user.password.startswith("argon2$"))
        self.assertTrue(user.check_password(data["password"]))
        self.assertIsNotNone(user.consent_at)
        self.assertEqual(user.role, User.Role.USER)
        self.assertEqual(self.send("/api/register", data).status_code, 400)

    def test_access_login_logout_and_last_login(self):
        self.assertRedirects(self.client.get("/account/"), "/login/?next=/account/")
        self.assertEqual(self.client.get("/api/profile").status_code, 401)
        self.assertEqual(self.login_api(password="incorrect").status_code, 401)
        self.assertEqual(self.login_api(email=self.user.email.upper()).status_code, 200)
        self.user.refresh_from_db()
        self.assertIsNotNone(self.user.last_login)
        self.assertEqual(self.session_data()["_auth_user_id"], str(self.user.pk))
        self.assertContains(self.client.get("/account/"), "Мои обращения")
        self.assertEqual(self.send("/api/logout").status_code, 200)
        self.assertEqual(self.client.get("/api/profile").status_code, 401)
        self.assertEqual(list(self.user.actions.order_by("id").values_list("action", flat=True)), ["login", "logout"])

    def test_profile_update_and_password_change(self):
        self.assertEqual(self.login_api().status_code, 200)
        fail = self.send("/api/profile", {"name": "Другое имя", "email": self.other.email.upper()}, "put")
        self.assertEqual(fail.status_code, 400)
        good = self.send("/api/profile", {"name": "Другое имя", "email": "new@example.test"}, "put")
        self.assertEqual(good.json()["profile"]["name"], "Другое имя")
        self.user.refresh_from_db()
        data = {"old_password": "wrong", "new_password1": "Snow.Route618", "new_password2": "Snow.Route618"}
        self.assertEqual(self.send("/api/password", data).status_code, 400)
        data["old_password"] = self.password
        self.assertEqual(self.send("/api/password", data).status_code, 200)
        self.assertEqual(self.client.get("/api/profile").status_code, 200)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(data["new_password1"]))
        self.assertFalse(self.user.check_password(self.password))
        self.assertIn(UserAction.Kind.PROFILE, self.user.actions.values_list("action", flat=True))
        self.assertIn(UserAction.Kind.PASSWORD, self.user.actions.values_list("action", flat=True))

    def test_feedback_validation_and_ownership(self):
        self.login_api()
        Feedback.objects.create(user=self.other, subject="Чужое", message="Это чужое обращение.")
        value = {"subject": "Хороший тур", "message": "Поездка прошла отлично.", "rating": 6}
        self.assertEqual(self.send("/api/feedback", value).status_code, 400)
        value["rating"] = 5
        response = self.send("/api/feedback", value)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["item"]["status"], "new")
        own = self.client.get("/api/feedback").json()["items"]
        self.assertEqual([item["subject"] for item in own], ["Хороший тур"])
        self.assertIn(UserAction.Kind.FEEDBACK, self.user.actions.values_list("action", flat=True))

    def test_search_view_history_slider_and_privacy(self):
        self.assertContains(self.client.get("/"), "data-slide ", count=3)
        self.assertEqual(self.client.get("/api/search?q=").status_code, 400)
        self.assertEqual(self.client.get("/api/search", {"q": "ПЕРЕЛЁТ"}).json()["items"][0]["name"], self.tour.name)
        self.assertEqual(self.client.get(self.tour.get_absolute_url()).status_code, 200)
        for suffix in ("a", "b", "c", "d", "e"):
            self.client.get("/api/search", {"q": "search" + suffix})
        session = self.session_data()
        self.assertEqual(session["search_history"], ["searche", "searchd", "searchc", "searchb", "searcha"])
        self.assertEqual(session["last_viewed"], [self.tour.pk])
        self.assertIn("attachment", self.client.get("/privacy/download/")["Content-Disposition"])
        self.assertContains(self.client.get("/register/"), 'target="_blank"')

    def test_cart_merge_checkout_and_order_ownership(self):
        row = {"product_id": self.tour.pk, "quantity": 2}
        self.assertEqual(self.send("/api/cart/restore", {"items": [row]}).json()["count"], 2)
        self.assertEqual(self.send("/api/cart", row, "put").json()["count"], 2)
        self.assertEqual(self.session_data()["cart"], [row])
        self.assertEqual(self.send("/api/orders").status_code, 401)
        CartItem.objects.create(user=self.user, product=self.tour, quantity=1)
        CartItem.objects.create(user=self.other, product=self.tour, quantity=2)
        self.login_api()
        self.assertEqual(CartItem.objects.get(user=self.user).quantity, 3)
        self.tour.available = False
        self.tour.save(update_fields=["available"])
        self.assertEqual(self.send("/api/orders").status_code, 400)
        self.assertEqual(Order.objects.count(), 0)
        self.tour.available = True
        self.tour.save(update_fields=["available"])
        response = self.send("/api/orders")
        self.assertEqual(response.status_code, 201)
        order = Order.objects.get(user=self.user)
        self.assertEqual(order.total, Decimal("269700.00"))
        self.assertEqual(order.items.get().quantity, 3)
        self.assertEqual(response.json()["cart"]["count"], 0)
        self.assertEqual(self.session_data()["cart"], [])
        self.assertEqual(CartItem.objects.filter(user=self.other).count(), 1)
        self.assertEqual(self.send("/api/orders").status_code, 400)
        self.send("/api/logout")
        self.login_api(email=self.other.email)
        self.assertEqual(self.client.get("/api/orders").json()["items"], [])

    def test_admin_posts_catalog_and_moderates_feedback(self):
        admin = User.objects.create_superuser("admin@example.test", "Администратор", self.password)
        self.login_api(email=admin.email)
        feedback = Feedback.objects.create(user=self.user, subject="Вопрос", message="Заявка для модерации.")
        self.assertEqual(self.client.get("/admin/agency/product/?o=4").status_code, 200)
        self.assertEqual(self.client.get("/admin/agency/user/add/").status_code, 200)
        token = self.client.cookies[settings.CSRF_COOKIE_NAME].value
        response = self.client.post(
            f"/admin/agency/feedback/{feedback.pk}/change/",
            {"status": Feedback.Status.RESOLVED, "csrfmiddlewaretoken": token},
        )
        self.assertEqual(response.status_code, 302)
        feedback.refresh_from_db()
        self.assertEqual(feedback.status, Feedback.Status.RESOLVED)
