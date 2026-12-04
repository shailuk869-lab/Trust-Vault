from django.urls import path
from . import views

app_name = "sharing"

urlpatterns = [
    path("", views.manage_permissions_overview_view, name="overview"),
    path("shared-with-me/", views.shared_with_me_view, name="shared_with_me"),
    path("document/<uuid:document_id>/", views.manage_document_shares_view, name="manage_document"),
    path(
        "document/<uuid:document_id>/permission/<int:permission_id>/update/",
        views.update_permission_view,
        name="update_permission",
    ),
    path(
        "document/<uuid:document_id>/permission/<int:permission_id>/revoke/",
        views.revoke_permission_view,
        name="revoke_permission",
    ),
]
