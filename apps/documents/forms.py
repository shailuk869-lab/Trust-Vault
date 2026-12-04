"""
Document upload form for TrustVault (FR-03).
"""

from django import forms
from django.core.exceptions import ValidationError

from apps.documents.validators import validate_uploaded_file


class DocumentUploadForm(forms.Form):
    file = forms.FileField(
        required=True,
        widget=forms.ClearableFileInput(
            attrs={
                "class": "form-control",
                "accept": ".pdf,.png,.jpg,.jpeg,.txt,.csv",
            }
        ),
        help_text="Allowed types: PDF, PNG, JPG, JPEG, TXT, CSV (max 10 MB).",
    )

    def clean_file(self):
        uploaded = self.cleaned_data.get("file")
        try:
            validated = validate_uploaded_file(uploaded)
        except ValidationError as exc:
            raise forms.ValidationError(exc.messages)
        self.validated_metadata = validated
        return uploaded
