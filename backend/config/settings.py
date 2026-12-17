"""Django settings for the Weather-Aware Truck Routing backend."""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-secret-key-change-in-production",
)
DEBUG = os.environ.get("DJANGO_DEBUG", "0").lower() in ("1", "true", "yes")

ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "api",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "truck-weather-cache",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

CORS_ALLOWED_ORIGINS = [
    o.strip()
    for o in os.environ.get(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    ).split(",")
    if o.strip()
]

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "60/min",
    },
    "EXCEPTION_HANDLER": "api.exceptions.custom_exception_handler",
}

MAPBOX_TOKEN = os.environ.get("MAPBOX_TOKEN", "")
USE_MOCKS = os.environ.get("USE_MOCKS", "0").lower() in ("1", "true", "yes")
WEATHER_CACHE_TTL = 1800  # 30 minutes
ROUTING_CACHE_TTL = 6 * 3600  # 6 hours
GEOCODE_CACHE_TTL = 24 * 3600  # 24 hours

ROUTING_PROVIDER = os.environ.get("ROUTING_PROVIDER", "ors").lower()
ROUTING_FALLBACKS = [
    p.strip().lower()
    for p in os.environ.get("ROUTING_FALLBACKS", "osrm,mock").split(",")
    if p.strip()
]
ORS_API_KEY = os.environ.get("ORS_API_KEY", "")
ORS_DAILY_LIMIT = int(os.environ.get("ORS_DAILY_LIMIT", "2000"))
ORS_TRUCK_WEIGHT_T = os.environ.get("ORS_TRUCK_WEIGHT_T", "").strip()
ORS_TRUCK_HEIGHT_M = os.environ.get("ORS_TRUCK_HEIGHT_M", "").strip()
OSRM_URL = os.environ.get("OSRM_URL", "https://router.project-osrm.org").rstrip("/")
GEOCODER = os.environ.get("GEOCODER", "ors").lower()
