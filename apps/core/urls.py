from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("", views.home_or_dashboard, name="dashboard"),
    path("health/", views.health_check, name="health"),
]
