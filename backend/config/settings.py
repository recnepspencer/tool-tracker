import os
from pathlib import Path

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DJANGO_DEBUG", "0") == "1"
NELSON_ENVIRONMENT = os.getenv("NELSON_ENVIRONMENT", "development" if DEBUG else "production")
ALLOWED_HOSTS = os.getenv("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "backend_platform.apps.BackendPlatformConfig",
    "cleanforce_identity.apps.CleanForceIdentityConfig",
    "companies",
    "equipment",
    "work",
    "evidence",
    "accounts",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "accounts.middleware.BrowserSecurityMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
STATIC_URL = "static/"
MEDIA_ROOT = os.getenv("NELSON_MEDIA_ROOT", str(Path(__file__).resolve().parents[1] / "media"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 9 * 1024 * 1024
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.getenv("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.getenv("POSTGRES_PORT", "55432"),
    }
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
USE_TZ = True
TIME_ZONE = "UTC"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
NELSON_TRUSTED_PROXY_IPS = tuple(filter(None, os.getenv("NELSON_TRUSTED_PROXY_IPS", "").split(",")))
PLATFORM_DEFAULT_RETURN_URL = "/api/docs"
PLATFORM_ALLOWED_RETURN_ORIGINS = ()
IDENTITY_IMPERSONATION_AUTHORIZER = ""
PLATFORM_PUBLIC_BASE_URL = os.getenv("NELSON_APP_URL", "http://127.0.0.1:5173")
CSRF_TRUSTED_ORIGINS = [PLATFORM_PUBLIC_BASE_URL.rstrip("/")]
if DEBUG:
    CSRF_TRUSTED_ORIGINS += [
        "http://127.0.0.1:4173",
        "http://localhost:4173",
        "http://localhost:5173",
    ]
PLATFORM_PASSWORD_RESET_URL = "/reset-password"
BREVO_API_KEY = os.getenv("BREVO_API_KEY", "")
EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "accounts.mail_backends.BrevoEmailBackend"
    if BREVO_API_KEY
    else "django.core.mail.backends.filebased.EmailBackend"
    if DEBUG
    else "django.core.mail.backends.smtp.EmailBackend",
)
EMAIL_FILE_PATH = os.getenv(
    "NELSON_MAIL_ROOT", str(Path(__file__).resolve().parents[2] / "artifacts" / "mail")
)
EMAIL_HOST = os.getenv("EMAIL_HOST", "localhost")
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "1") == "1"
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "Tool Tracker <noreply@localhost>")
# Sign-in providers appear on the account screens once their client ID and secret are set.
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
MICROSOFT_CLIENT_ID = os.getenv("MICROSOFT_CLIENT_ID", "")
MICROSOFT_CLIENT_SECRET = os.getenv("MICROSOFT_CLIENT_SECRET", "")
# One Procore app (a Developer Managed Service Account) serves every company that installs it,
# so its credentials are server settings, never stored per company or sent to the browser.
# For Procore's developer sandbox use https://sandbox.procore.com and
# https://login-sandbox.procore.com with the sandbox credentials.
PROCORE_CLIENT_ID = os.getenv("PROCORE_CLIENT_ID", "")
PROCORE_CLIENT_SECRET = os.getenv("PROCORE_CLIENT_SECRET", "")
PROCORE_API_URL = os.getenv("PROCORE_API_URL", "https://api.procore.com").rstrip("/")
PROCORE_LOGIN_URL = os.getenv("PROCORE_LOGIN_URL", "https://login.procore.com").rstrip("/")
if DEBUG and os.getenv("NELSON_FAST_PASSWORD_HASHING") == "1":
    # Browser suites create many accounts; production-strength hashing would dominate their runtime.
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
