from django.urls import path
from . import views

app_name = "audit"

urlpatterns = [
    path("", views.audit_history_view, name="history"),
    path("api/verify/", views.audit_integrity_api, name="verify_api"),
]
