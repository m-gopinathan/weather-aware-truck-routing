"""API URL routing."""

from django.urls import path

from api.views import analyze, geocode, health

urlpatterns = [
    path("health/", health, name="health"),
    path("geocode/", geocode, name="geocode"),
    path("analyze/", analyze, name="analyze"),
]
