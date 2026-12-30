from django.contrib import admin

from .models import Booking


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "session", "status", "payment_status", "amount", "created_at"]
    list_filter = ["status", "payment_status"]
    search_fields = ["user__email", "session__title", "razorpay_order_id"]
    raw_id_fields = ["user", "session"]
