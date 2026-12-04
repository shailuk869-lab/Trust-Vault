from django.urls import path
from . import views

app_name = "documents"

urlpatterns = [
    path("", views.my_documents_view, name="my_documents"),
    path("upload/", views.upload_document_view, name="upload"),
    path("<uuid:document_id>/", views.document_detail_view, name="detail"),
    path("<uuid:document_id>/viewer/", views.viewer_view, name="viewer"),
    path("<uuid:document_id>/view/", views.stream_view_document, name="stream_view"),
    path("<uuid:document_id>/download/", views.download_document_view, name="download"),
    path("<uuid:document_id>/delete/", views.delete_document_view, name="delete"),
]
