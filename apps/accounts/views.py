"""
Account views: registration, login, logout, profile, password change, and
authenticated recipient lookup API.
"""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login as auth_login, logout as auth_logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.accounts.forms import (
    RegistrationForm,
    TrustVaultLoginForm,
    TrustVaultPasswordChangeForm,
)

User = get_user_model()


def _safe_audit_log(*, actor, action, request=None, document=None, metadata=None):
    """Invoke the central audit service once Phase 6 is installed."""
    try:
        from apps.audit.services import record_audit_event
    except ImportError:
        return
    record_audit_event(
        actor=actor,
        action=action,
        request=request,
        document=document,
        metadata=metadata or {},
    )


@never_cache
def register_view(request):
    """Register a new TrustVault user account (FR-01)."""
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    if request.method == "POST":
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            _safe_audit_log(
                actor=user,
                action="USER_REGISTER",
                request=request,
                metadata={"username": user.username},
            )
            messages.success(request, "Account created successfully. Please sign in.")
            return redirect("accounts:login")
    else:
        form = RegistrationForm()

    return render(request, "accounts/register.html", {"form": form})


@never_cache
def login_view(request):
    """Authenticate user and establish a secure session (FR-02)."""
    if request.user.is_authenticated:
        return redirect("core:dashboard")

    next_url = request.POST.get("next") or request.GET.get("next") or ""

    if request.method == "POST":
        form = TrustVaultLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            auth_login(request, user)
            _safe_audit_log(
                actor=user,
                action="USER_LOGIN",
                request=request,
                metadata={"username": user.username},
            )
            if next_url and url_has_allowed_host_and_scheme(
                url=next_url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return redirect(next_url)
            return redirect(settings.LOGIN_REDIRECT_URL)
        _safe_audit_log(
            actor=None,
            action="USER_LOGIN_FAILED",
            request=request,
            metadata={"attempted_username": request.POST.get("username", "")[:150]},
        )
    else:
        form = TrustVaultLoginForm(request)

    return render(request, "accounts/login.html", {"form": form, "next": next_url})


@login_required
@require_POST
def logout_view(request):
    """Invalidate the current session via POST only (FR-02, FR-13)."""
    user = request.user
    _safe_audit_log(
        actor=user,
        action="USER_LOGOUT",
        request=request,
        metadata={"username": user.username},
    )
    auth_logout(request)
    messages.info(request, "You have been signed out securely.")
    return redirect("accounts:login")


@login_required
def profile_view(request):
    """Display the signed-in user's profile and password update form."""
    if request.method == "POST":
        password_form = TrustVaultPasswordChangeForm(request.user, request.POST)
        if password_form.is_valid():
            user = password_form.save()
            update_session_auth_hash(request, user)
            _safe_audit_log(
                actor=user,
                action="PASSWORD_CHANGED",
                request=request,
                metadata={"username": user.username},
            )
            messages.success(request, "Your password has been updated.")
            return redirect("accounts:profile")
    else:
        password_form = TrustVaultPasswordChangeForm(request.user)

    return render(
        request,
        "accounts/profile.html",
        {"password_form": password_form},
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def recipient_lookup_api(request):
    """Return matching registered users (excluding self) for sharing autocomplete."""
    query = request.GET.get("q", "").strip()
    users_qs = User.objects.filter(is_active=True).exclude(pk=request.user.pk)
    if query:
        users_qs = users_qs.filter(
            Q(username__icontains=query)
            | Q(email__icontains=query)
            | Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
        )
    users = users_qs.order_by("username")[:15]
    results = [
        {
            "id": u.pk,
            "username": u.username,
            "full_name": u.get_full_name() or u.username,
            "email": u.email,
        }
        for u in users
    ]
    return Response({"recipients": results})
