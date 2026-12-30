from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("bookings", views.BookingViewSet, basename="booking")
urlpatterns = [
    *router.urls,
    path("payments/webhook/", views.RazorpayWebhookView.as_view()),
    path("creator/bookings/", views.CreatorBookingListView.as_view()),
    path("creator/stats/", views.CreatorStatsView.as_view()),
]
