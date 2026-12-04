"""
Forms for sharing documents and updating recipient permissions (FR-05).
"""

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.sharing.models import DocumentPermission

User = get_user_model()


class ShareDocumentForm(forms.Form):
    recipient = forms.CharField(
        max_length=254,
        required=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter registered username or email",
                "autocomplete": "off",
            }
        ),
        help_text="Enter the username or email of an existing registered TrustVault user.",
    )
    permission = forms.ChoiceField(
        choices=DocumentPermission.PermissionLevel.choices,
        initial=DocumentPermission.PermissionLevel.VIEW,
        widget=forms.Select(attrs={"class": "form-select"}),
    )

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

    def clean_recipient(self):
        identifier = self.cleaned_data["recipient"].strip()
        user = User.objects.filter(
            Q(username__iexact=identifier) | Q(email__iexact=identifier),
            is_active=True,
        ).first()
        if user is None:
            raise forms.ValidationError("No active registered user found matching that username or email.")
        if self.owner and user.pk == self.owner.pk:
            raise forms.ValidationError("You already own this document and cannot share it with yourself.")
        return user


class UpdatePermissionForm(forms.Form):
    permission = forms.ChoiceField(
        choices=DocumentPermission.PermissionLevel.choices,
        widget=forms.Select(attrs={"class": "form-select form-select-sm"}),
    )
