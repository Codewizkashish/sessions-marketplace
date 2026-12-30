from pathlib import Path

from django.conf import settings
from django.db import connection
from django.http import HttpResponse
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes
from rest_framework.response import Response


@api_view(["GET"])
@authentication_classes([])
@permission_classes([])
@throttle_classes([])
def health(request):
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return Response({"status": "ok"})


# Same policy as frontend/nginx.conf.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; script-src 'self' https://*.razorpay.com; "
    "connect-src 'self' https://*.razorpay.com; frame-src https://*.razorpay.com; "
    "img-src 'self' https: data: blob:; style-src 'self' 'unsafe-inline'; "
    "font-src 'self' data:; base-uri 'self'; frame-ancestors 'none'"
)


def frontend(request):
    """Serve the built single-page app where there is no Nginx in front."""
    page = Path(settings.FRONTEND_DIR, "index.html").read_bytes()
    headers = {
        "Cache-Control": "no-cache",
        "Content-Security-Policy": CONTENT_SECURITY_POLICY,
        # Django's default, "same-origin", cuts Razorpay off from the bank window it
        # opens, which then stays blank.
        "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
        "Referrer-Policy": "strict-origin-when-cross-origin",
    }
    return HttpResponse(page, headers=headers)
