from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from core.views import frontend, health

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health),
    path("api/", include("accounts.urls")),
    path("api/", include("catalog.urls")),
    path("api/", include("bookings.urls")),
]

if settings.FRONTEND_DIR:
    # The single-page app handles every address that is not ours.
    urlpatterns.append(re_path(r"^(?!(?:api|admin|static|assets)/)", frontend))
