"""Connect NYC: one Django application backed by MySQL."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY or SECRET_KEY == "replace-with-a-random-secret":
    raise ImproperlyConfigured(
        "Set DJANGO_SECRET_KEY; run python3 scripts/create_env.py for a local demo."
    )
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
DEMO_MODE = os.environ.get("DEMO_MODE", "0") == "1"

# E05 automated moderation (moderation/automod.py). Blocked terms are rejected
# outright; add them as a comma-separated MODERATION_BLOCKED_TERMS environment value.
MODERATION_BLOCKED_TERMS = [
    term
    for term in os.environ.get("MODERATION_BLOCKED_TERMS", "").split(",")
    if term.strip()
]
MODERATION_AUTO_HIDE_FLAGS = (
    3  # distinct eligible flags that hide an item until an admin decides
)
MODERATION_FLAGGER_MIN_AGE_HOURS = 24  # account age when a flag is submitted
MODERATION_TRUSTED_MIN_REVIEWS = (
    3  # published reviews, with none removed, to skip soft rules
)
MODERATION_TRUSTED_MIN_AGE_HOURS = 24  # ...counting only reviews at least this old
MODERATION_REPEAT_OFFENDER_REMOVALS = 2  # removals after which every new review is held
MODERATION_BURST_LIMIT = (
    3  # earlier reviews within the window before the next one is held
)
MODERATION_BURST_MINUTES = 10
MODERATION_COMMENT_BURST_LIMIT = (
    10  # earlier forum comments within the window before the next one is held
)

# E07 US27 availability alerts for followers (proposed; see docs/E07-NOTIFICATIONS.md).
# A hotspot "may be down" when this many different people report it Unavailable within
# the window, or when its E06 reliability score falls below ALERT_BELOW percent. It
# counts as working again at RECOVER_AT percent; the gap prevents repeated alerts.
AVAILABILITY_ALERT_UNAVAILABLE_REPORTS = 3
AVAILABILITY_ALERT_WINDOW_HOURS = 24
AVAILABILITY_ALERT_BELOW = 50
AVAILABILITY_RECOVER_AT = 70

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "hotspots.apps.HotspotsConfig",
    "reviews.apps.ReviewsConfig",
    "availability.apps.AvailabilityConfig",
    "accounts.apps.AccountsConfig",
    "moderation.apps.ModerationConfig",
    "forum.apps.ForumConfig",
    "notifications.apps.NotificationsConfig",
    "places.apps.PlacesConfig",
    "concierge.apps.ConciergeConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.throttling.LoginCooldownHeaders",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "accounts.context_processors.roles",
                "notifications.context_processors.notifications",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.environ.get("MYSQL_DATABASE", "connectnyc"),
        "USER": os.environ.get("MYSQL_USER", "connectnyc"),
        "PASSWORD": os.environ.get("MYSQL_PASSWORD", ""),
        "HOST": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "PORT": os.environ.get("MYSQL_PORT", "3306"),
        "OPTIONS": {
            "charset": "utf8mb4",
            "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
        },
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# E02 account access. Django stores salted PBKDF2-SHA256 password hashes, never plain text.
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "hotspots:map"
LOGOUT_REDIRECT_URL = "hotspots:map"
LANGUAGE_CODE = "en-us"
TIME_ZONE = "America/New_York"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
MAP_TILE_URL = os.environ.get(
    "MAP_TILE_URL", "https://tile.openstreetmap.org/{z}/{x}/{y}.png"
)
MAP_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
# The optional Node runtime keeps model credentials outside the Django/browser API.
AGENT_ENABLED = os.environ.get("AGENT_ENABLED", "0") == "1"
if AGENT_ENABLED:
    ALLOWED_HOSTS = list(dict.fromkeys([*ALLOWED_HOSTS, "127.0.0.1", "localhost"]))
AGENT_SERVICE_URL = os.environ.get(
    "AGENT_SERVICE_URL", "http://127.0.0.1:8090" if AGENT_ENABLED else ""
).rstrip("/")
AGENT_SERVICE_TOKEN = os.environ.get("AGENT_SERVICE_TOKEN", "")
AGENT_CONNECT_TIMEOUT = 3
AGENT_READ_TIMEOUT = 75
# External location lookups require an explicit deployment opt-in. Queries are
# submitted searches, never autocomplete; the shared database enforces caching
# and provider-wide request pacing across web workers.
GEOCODING_ENABLED = os.environ.get("GEOCODING_ENABLED", "0") == "1"
GEOCODING_URL = os.environ.get(
    "GEOCODING_URL", "https://nominatim.openstreetmap.org/search"
)
GEOCODING_USER_AGENT = os.environ.get(
    "GEOCODING_USER_AGENT",
    "ConnectNYC/1.0 (https://github.com/gcivil-nyu-org/team2-mon-fall26)",
)
GEOCODING_TIMEOUT = 5
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
# Send the origin on cross-origin tile requests, as required by the tile provider.
SECURE_REFERRER_POLICY = "strict-origin-when-cross-origin"
# Enable these behind HTTPS on AWS; the local demo uses HTTP on loopback only.
SECURE_SSL_REDIRECT = os.environ.get("DJANGO_ENFORCE_HTTPS", "0") == "1"
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
SECURE_HSTS_SECONDS = 3600 if SECURE_SSL_REDIRECT else 0
SESSION_COOKIE_SECURE = (
    SECURE_SSL_REDIRECT or os.environ.get("DJANGO_SECURE_COOKIES", "0") == "1"
)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
# Behind an HTTPS load balancer (e.g. AWS), list the public origin(s) so login and
# sign-up forms pass CSRF checks, and trust the proxy's X-Forwarded-Proto header.
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
if os.environ.get("DJANGO_BEHIND_HTTPS_PROXY", "0") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
