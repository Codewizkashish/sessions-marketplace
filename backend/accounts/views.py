import secrets

from django.conf import settings
from django.http import Http404
from rest_framework import status
from rest_framework.exceptions import AuthenticationFailed, ValidationError
from rest_framework.generics import RetrieveUpdateAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from core.throttling import UploadThrottleMixin

from . import oauth
from .demo import demo_user
from .models import User
from .serializers import MeSerializer

OAUTH_COOKIE = "oauth_flow"
OAUTH_COOKIE_MAX_AGE = 600
AUTH_PATH = "/api/auth/"


def _set_cookie(response, name, value, max_age):
    # HttpOnly keeps it from scripts; SameSite=Lax stops cross-site POSTs using it.
    response.set_cookie(
        name,
        value,
        max_age=max_age,
        path=AUTH_PATH,
        httponly=True,
        secure=settings.IS_HTTPS,
        samesite="Lax",
    )


def login_response(user, is_new=False):
    """Access token in the body, refresh token in an HttpOnly cookie."""
    if not user.is_active:
        raise AuthenticationFailed("This account has been disabled.")
    refresh = RefreshToken.for_user(user)
    response = Response(
        {
            "access": str(refresh.access_token),
            "user": MeSerializer(user).data,
            "is_new": is_new,
        }
    )
    max_age = int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds())
    _set_cookie(response, settings.REFRESH_COOKIE, str(refresh), max_age)
    return response


class PublicAuthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def get_authenticate_header(self, request):
        # Without this, DRF turns 401 into 403 on views that have no authenticators.
        return "Bearer"


class AuthConfigView(PublicAuthView):
    def get(self, request):
        return Response(
            {
                "providers": oauth.enabled_providers(),
                "demo_login": settings.DEMO_LOGIN_ENABLED,
            }
        )


class OAuthStartView(PublicAuthView):
    throttle_scope = "auth"

    def post(self, request, provider):
        if provider not in oauth.enabled_providers():
            raise Http404
        state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
        response = Response({"authorize_url": oauth.authorize_url(provider, state, verifier)})
        # Binding the flow to this browser prevents login CSRF.
        _set_cookie(response, OAUTH_COOKIE, f"{provider}:{state}:{verifier}", OAUTH_COOKIE_MAX_AGE)
        return response


class OAuthCallbackView(PublicAuthView):
    throttle_scope = "auth"

    def post(self, request, provider):
        if provider not in oauth.enabled_providers():
            raise Http404
        code, state = request.data.get("code"), request.data.get("state")
        parts = request.COOKIES.get(OAUTH_COOKIE, "").split(":")
        if not (isinstance(code, str) and isinstance(state, str) and code and len(parts) == 3):
            raise ValidationError({"detail": "This sign-in attempt has expired. Please try again."})
        cookie_provider, cookie_state, verifier = parts
        if cookie_provider != provider or not secrets.compare_digest(
            cookie_state.encode(), state.encode()
        ):
            raise ValidationError({"detail": "This sign-in attempt is not valid. Please try again."})
        try:
            profile = oauth.fetch_profile(provider, code, verifier)
        except oauth.OAuthError as exc:
            raise ValidationError({"detail": str(exc)}) from exc
        response = login_response(*oauth.get_or_create_user(provider, profile))
        response.delete_cookie(OAUTH_COOKIE, path=AUTH_PATH)
        return response


class DemoLoginView(PublicAuthView):
    """Local-only shortcut so the app can be tried before OAuth keys exist."""

    throttle_scope = "auth"

    def post(self, request):
        if not settings.DEMO_LOGIN_ENABLED:
            raise Http404
        role = request.data.get("role")
        if role not in User.Role.values:
            raise ValidationError({"role": "Choose 'user' or 'creator'."})
        return login_response(demo_user(role))


class RefreshView(PublicAuthView):
    throttle_scope = "refresh"

    def post(self, request):
        try:
            refresh = RefreshToken(request.COOKIES.get(settings.REFRESH_COOKIE, ""))
            user = User.objects.get(pk=refresh["user_id"], is_active=True)
        except (TokenError, User.DoesNotExist) as exc:
            raise AuthenticationFailed("Please sign in again.") from exc
        return Response({"access": str(refresh.access_token), "user": MeSerializer(user).data})


class LogoutView(PublicAuthView):
    throttle_scope = "refresh"

    def post(self, request):
        try:
            RefreshToken(request.COOKIES.get(settings.REFRESH_COOKIE, "")).blacklist()
        except TokenError:
            pass  # Already expired or revoked: signing out still succeeds.
        response = Response(status=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(settings.REFRESH_COOKIE, path=AUTH_PATH)
        return response


class MeView(UploadThrottleMixin, RetrieveUpdateAPIView):
    serializer_class = MeSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class BecomeCreatorView(APIView):
    def post(self, request):
        request.user.role = User.Role.CREATOR
        request.user.save(update_fields=["role"])
        return Response(MeSerializer(request.user).data)
