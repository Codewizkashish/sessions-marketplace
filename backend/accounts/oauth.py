"""OAuth 2.0 authorization-code flow (with state and PKCE) for Google and GitHub."""

import base64
import hashlib
from dataclasses import dataclass
from urllib.parse import urlencode

import requests
from django.conf import settings
from django.db import transaction

from .models import SocialAccount, User

TIMEOUT = 10


class OAuthError(Exception):
    """The message is safe to show to the user."""


@dataclass(frozen=True)
class Profile:
    uid: str
    email: str
    name: str
    avatar_url: str


@dataclass(frozen=True)
class Provider:
    authorize_url: str
    token_url: str
    scope: str


PROVIDERS = {
    "google": Provider(
        "https://accounts.google.com/o/oauth2/v2/auth",
        "https://oauth2.googleapis.com/token",
        "openid email profile",
    ),
    "github": Provider(
        "https://github.com/login/oauth/authorize",
        "https://github.com/login/oauth/access_token",
        "read:user user:email",
    ),
}


def enabled_providers():
    return [name for name in PROVIDERS if all(settings.OAUTH_CREDENTIALS[name])]


def redirect_uri(name):
    return f"{settings.SITE_URL}/auth/callback/{name}"


def authorize_url(name, state, verifier):
    digest = hashlib.sha256(verifier.encode()).digest()
    params = {
        "client_id": settings.OAUTH_CREDENTIALS[name][0],
        "redirect_uri": redirect_uri(name),
        "response_type": "code",
        "scope": PROVIDERS[name].scope,
        "state": state,
        "code_challenge": base64.urlsafe_b64encode(digest).rstrip(b"=").decode(),
        "code_challenge_method": "S256",
    }
    if name == "google":
        params["prompt"] = "select_account"
    return f"{PROVIDERS[name].authorize_url}?{urlencode(params)}"


def _call(method, url, **kwargs):
    try:
        response = requests.request(method, url, timeout=TIMEOUT, **kwargs)
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        raise OAuthError("The sign-in provider did not accept the request. Please try again.") from exc


def fetch_profile(name, code, verifier):
    client_id, client_secret = settings.OAUTH_CREDENTIALS[name]
    token_data = _call(
        "POST",
        PROVIDERS[name].token_url,
        headers={"Accept": "application/json"},
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "code_verifier": verifier,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri(name),
        },
    )
    # GitHub reports a bad code with HTTP 200 and an "error" field.
    token = token_data.get("access_token")
    if not token:
        raise OAuthError("This sign-in link has expired. Please try again.")
    headers = {"Authorization": f"Bearer {token}"}
    return _google_profile(headers) if name == "google" else _github_profile(headers)


def _google_profile(headers):
    data = _call("GET", "https://openidconnect.googleapis.com/v1/userinfo", headers=headers)
    if not data.get("email") or data.get("email_verified") is not True:
        raise OAuthError("Your Google account needs a verified email address.")
    return Profile(str(data["sub"]), data["email"], data.get("name", ""), data.get("picture", ""))


def _github_profile(headers):
    headers = {**headers, "Accept": "application/vnd.github+json"}
    data = _call("GET", "https://api.github.com/user", headers=headers)
    emails = _call("GET", "https://api.github.com/user/emails", headers=headers)
    email = next((e["email"] for e in emails if e["primary"] and e["verified"]), None)
    if not email:
        raise OAuthError("Your GitHub account needs a verified primary email address.")
    return Profile(
        str(data["id"]), email, data.get("name") or data["login"], data.get("avatar_url", "")
    )


@transaction.atomic
def get_or_create_user(provider, profile):
    """Return (user, created). Accounts are linked by provider-verified email."""
    account = (
        SocialAccount.objects.select_related("user")
        .filter(provider=provider, uid=profile.uid)
        .first()
    )
    if account:
        return account.user, False
    email = profile.email.strip().lower()
    user, created = User.objects.get_or_create(
        email=email,
        defaults={"name": profile.name[:120], "provider_avatar_url": profile.avatar_url[:500]},
    )
    if created:
        user.set_unusable_password()
        user.save(update_fields=["password"])
    SocialAccount.objects.get_or_create(
        provider=provider, uid=profile.uid, defaults={"user": user}
    )
    return user, created
