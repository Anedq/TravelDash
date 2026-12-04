import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.core.management.utils import get_random_secret_key
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DEBUG = os.getenv("DJANGO_DEBUG", "1") == "1"
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("Задайте DJANGO_SECRET_KEY в .env.")
    key_file = BASE_DIR / ".django-dev-key"
    try:
        with os.fdopen(os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            f.write(get_random_secret_key())
    except FileExistsError:
        pass
    SECRET_KEY = key_file.read_text(encoding="utf-8")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",")
    if host.strip() and host.strip() != "*"
]
render_hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
if not ALLOWED_HOSTS:
    ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
    if not DEBUG and not render_hostname:
        # Allow Netrun until its assigned hostname is configured explicitly.
        ALLOWED_HOSTS.append(".netrun.io")
# Render provides the service's exact public hostname. Include it for both
# health checks and the HTTPS origin checks on login and registration forms.
if not DEBUG and render_hostname and render_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_hostname)
CSRF_TRUSTED_ORIGINS = [
    f"https://{host}" for host in ALLOWED_HOSTS if not DEBUG and not host.startswith(".")
] + [
    origin.strip()
    for origin in os.getenv("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if not DEBUG and os.getenv("DJANGO_TRUST_PROXY_HTTPS") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = not DEBUG and os.getenv("DJANGO_SECURE_SSL_REDIRECT") == "1"
SECURE_HSTS_SECONDS = int(os.getenv("DJANGO_HSTS_SECONDS", "0")) if not DEBUG else 0

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "agency.apps.AgencyConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "agency.middleware.DatabaseSessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "agency.middleware.DatabaseErrorMiddleware",
]
if not DEBUG:
    MIDDLEWARE.insert(1, "travel_project.middleware.DeploymentStaticMiddleware")
ROOT_URLCONF = "travel_project.urls"
WSGI_APPLICATION = "travel_project.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
    ]},
}]

DATABASES = {"default": {
    "ENGINE": "django.db.backends.postgresql",
    "NAME": os.getenv("POSTGRES_DB", "traveldash"),
    "USER": os.getenv("POSTGRES_USER", "traveldash"),
    "PASSWORD": os.getenv("POSTGRES_PASSWORD", "traveldash_local"),
    "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
    "PORT": os.getenv("POSTGRES_PORT", "55432"),
    "OPTIONS": {"connect_timeout": 3},
}}
database_url = os.getenv("DATABASE_URL", "")
if database_url:
    database = dj_database_url.parse(database_url)
    if database["ENGINE"] != "django.db.backends.postgresql":
        raise ImproperlyConfigured("TravelDash использует PostgreSQL. Проверьте DATABASE_URL.")
    database.setdefault("OPTIONS", {}).setdefault("connect_timeout", 10)
    DATABASES["default"] = database
elif not DEBUG:
    for name in ("POSTGRES_HOST", "POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_PORT"):
        if not os.getenv(name):
            raise ImproperlyConfigured("Задайте DATABASE_URL или параметры сервера PostgreSQL.")

AUTH_USER_MODEL = "agency.User"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "account"
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
     "OPTIONS": {"user_attributes": ["name", "email"]}},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

SESSION_ENGINE = "django.contrib.sessions.backends.db"
SESSION_COOKIE_NAME = "traveldash_session"
SESSION_COOKIE_AGE = 60 * 60 * 24 * 14
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_NAME = "traveldash_csrf"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG
CSRF_FAILURE_VIEW = "agency.middleware.csrf_failure"
DATA_UPLOAD_MAX_MEMORY_SIZE = 128 * 1024

LANGUAGE_CODE = "ru"
TIME_ZONE = "Europe/Moscow"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
STATIC_URL = "/static/"
STATIC_ROOT = Path(os.getenv("DJANGO_STATIC_ROOT") or (BASE_DIR / "staticfiles"))
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
