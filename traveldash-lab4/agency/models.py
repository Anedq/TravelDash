from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.urls import reverse


class UserManager(BaseUserManager):
    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        return super().normalize_email(email).lower()

    def get_by_natural_key(self, username):
        return super().get_by_natural_key(self.normalize_email(username))

    def create_user(self, email, name, password=None, **extra_fields):
        if not email:
            raise ValueError("Укажите email.")
        user = self.model(email=self.normalize_email(email), name=name, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, name, password, **extra_fields):
        extra_fields.setdefault("role", User.Role.ADMIN)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields["role"] != User.Role.ADMIN or not extra_fields["is_superuser"]:
            raise ValueError("Суперпользователю нужна роль admin.")
        return self.create_user(email, name, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        USER = "user", "Пользователь"
        ADMIN = "admin", "Администратор"

    name = models.CharField("имя", max_length=100)
    email = models.EmailField("email", unique=True)
    # Django работает с атрибутом password; столбец PostgreSQL хранит только хэш.
    password = models.CharField("пароль", max_length=128, db_column="password_hash")
    role = models.CharField("роль", max_length=5, choices=Role.choices, default=Role.USER)
    created_at = models.DateTimeField("регистрация", auto_now_add=True)
    is_active = models.BooleanField("активен", default=True)
    consent_at = models.DateTimeField("согласие получено", null=True, blank=True)
    consent_version = models.CharField("версия согласия", max_length=24, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name"]
    EMAIL_FIELD = "email"
    objects = UserManager()

    class Meta:
        db_table = "users"
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="user_email_lower_unique"),
            models.CheckConstraint(condition=Q(role__in=("user", "admin")), name="user_valid_role"),
        ]

    @property
    def is_staff(self):
        return self.role == self.Role.ADMIN

    def save(self, *args, **kwargs):
        self.email = User.objects.normalize_email(self.email)
        return super().save(*args, **kwargs)

    def get_full_name(self):
        return self.name

    def get_short_name(self):
        return self.name

    def __str__(self):
        return self.email


class Manufacturer(models.Model):
    name = models.CharField("название", max_length=120, unique=True)

    class Meta:
        db_table = "manufacturers"
        ordering = ["name"]
        verbose_name = "туроператор"
        verbose_name_plural = "туроператоры"

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField("название", max_length=100)
    alias = models.SlugField("адрес", max_length=100, unique=True)

    class Meta:
        db_table = "categories"
        ordering = ["name"]
        verbose_name = "категория"
        verbose_name_plural = "категории"

    def __str__(self):
        return self.name


class Product(models.Model):
    manufacturer = models.ForeignKey(Manufacturer, models.PROTECT, verbose_name="туроператор")
    category = models.ForeignKey(Category, models.PROTECT, related_name="products", verbose_name="категория")
    name = models.CharField("название", max_length=160)
    alias = models.SlugField("адрес", max_length=110, unique=True)
    short_description = models.CharField("краткое описание", max_length=240)
    description = models.TextField("описание")
    price = models.DecimalField("цена за туриста", max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    image = models.ImageField("обложка", upload_to="tours/", blank=True)
    available = models.BooleanField("доступен", default=True)
    meta_keywords = models.CharField("ключевые слова", max_length=255, blank=True)
    meta_description = models.CharField("описание для поиска", max_length=240, blank=True)
    meta_title = models.CharField("заголовок для поиска", max_length=160, blank=True)

    class Meta:
        db_table = "products"
        ordering = ["id"]
        verbose_name = "тур"
        verbose_name_plural = "туры"
        constraints = [models.CheckConstraint(condition=Q(price__gte=0), name="product_price_nonnegative")]

    def get_absolute_url(self):
        return reverse("tour_detail", kwargs={"alias": self.alias})

    def __str__(self):
        return self.name


class ProductProperty(models.Model):
    product = models.ForeignKey(Product, models.CASCADE, related_name="properties", verbose_name="тур")
    property_name = models.CharField("свойство", max_length=100)
    property_value = models.CharField("значение", max_length=180)
    property_price = models.DecimalField(
        "доплата", max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)]
    )

    class Meta:
        db_table = "product_properties"
        verbose_name = "свойство тура"
        verbose_name_plural = "свойства тура"
        ordering = ["id"]
        constraints = [
            models.CheckConstraint(condition=Q(property_price__gte=0), name="property_price_nonnegative"),
        ]

    def __str__(self):
        return f"{self.property_name}: {self.property_value}"


class ProductImage(models.Model):
    product = models.ForeignKey(Product, models.CASCADE, related_name="images", verbose_name="тур")
    image = models.ImageField("фотография", upload_to="tour_gallery/")
    title = models.CharField("подпись", max_length=160)

    class Meta:
        db_table = "product_images"
        verbose_name = "фотография тура"
        verbose_name_plural = "фотографии тура"

    def __str__(self):
        return self.title


class Feedback(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "Новое"
        IN_PROGRESS = "in_progress", "В работе"
        RESOLVED = "resolved", "Решено"

    user = models.ForeignKey(User, models.CASCADE, related_name="feedback", verbose_name="пользователь")
    subject = models.CharField("тема", max_length=150)
    message = models.TextField("сообщение")
    rating = models.PositiveSmallIntegerField(
        "оценка", null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    status = models.CharField("статус", max_length=12, choices=Status.choices, default=Status.NEW)
    created_at = models.DateTimeField("создано", auto_now_add=True)

    class Meta:
        db_table = "feedback"
        ordering = ["-created_at", "-id"]
        verbose_name = "обращение"
        verbose_name_plural = "обратная связь"
        constraints = [
            models.CheckConstraint(condition=Q(rating__isnull=True) | Q(rating__range=(1, 5)), name="feedback_rating_range"),
            models.CheckConstraint(condition=Q(status__in=("new", "in_progress", "resolved")), name="feedback_valid_status"),
        ]

    def __str__(self):
        return self.subject


class UserAction(models.Model):
    class Kind(models.TextChoices):
        LOGIN = "login", "Вход"
        LOGOUT = "logout", "Выход"
        PROFILE = "profile_updated", "Изменение профиля"
        PASSWORD = "password_changed", "Смена пароля"
        FEEDBACK = "feedback_sent", "Отправка обращения"
        ORDER = "order_created", "Оформление заказа"

    user = models.ForeignKey(User, models.CASCADE, related_name="actions", verbose_name="пользователь")
    action = models.CharField("действие", max_length=32, choices=Kind.choices)
    page = models.CharField("маршрут", max_length=180)
    created_at = models.DateTimeField("время", auto_now_add=True)

    class Meta:
        db_table = "user_actions"
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "-created_at"], name="user_actions_recent_idx")]
        verbose_name = "действие"
        verbose_name_plural = "журнал действий"

    def __str__(self):
        return self.get_action_display()


MAX_TRAVELERS = 8


class CartItem(models.Model):
    user = models.ForeignKey(User, models.CASCADE, related_name="cart_items", verbose_name="пользователь")
    product = models.ForeignKey(Product, models.CASCADE, verbose_name="тур")
    quantity = models.PositiveSmallIntegerField("туристов", validators=[MinValueValidator(1), MaxValueValidator(MAX_TRAVELERS)])

    class Meta:
        db_table = "cart_items"
        verbose_name = "позиция корзины"
        verbose_name_plural = "позиции корзины"
        constraints = [
            models.UniqueConstraint(fields=["user", "product"], name="cart_one_row_per_tour"),
            models.CheckConstraint(condition=Q(quantity__range=(1, MAX_TRAVELERS)), name="cart_quantity_range"),
        ]


class Order(models.Model):
    user = models.ForeignKey(User, models.CASCADE, related_name="orders", verbose_name="пользователь")
    total = models.DecimalField("сумма", max_digits=16, decimal_places=2)
    created_at = models.DateTimeField("создан", auto_now_add=True)

    class Meta:
        db_table = "orders"
        ordering = ["-created_at", "-id"]
        verbose_name = "заказ"
        verbose_name_plural = "заказы"
        constraints = [models.CheckConstraint(condition=Q(total__gte=0), name="order_total_nonnegative")]

    def __str__(self):
        return f"Заказ №{self.pk}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, models.CASCADE, related_name="items", verbose_name="заказ")
    product = models.ForeignKey(Product, models.SET_NULL, null=True, blank=True, verbose_name="тур")
    product_name = models.CharField("название на момент заказа", max_length=160)
    unit_price = models.DecimalField("цена на момент заказа", max_digits=12, decimal_places=2)
    quantity = models.PositiveSmallIntegerField("туристов")

    class Meta:
        db_table = "order_items"
        ordering = ["id"]
        verbose_name = "позиция заказа"
        verbose_name_plural = "позиции заказа"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__range=(1, MAX_TRAVELERS)), name="order_quantity_range"),
            models.CheckConstraint(condition=Q(unit_price__gte=0), name="order_price_nonnegative"),
        ]
