from django.core.management.base import BaseCommand

from bookings.models import Booking
from bookings.services import process_refund


class Command(BaseCommand):
    help = "Retry refunds that failed because the payment provider was unavailable."

    def handle(self, *args, **options):
        pending = Booking.objects.filter(payment_status=Booking.Payment.REFUND_PENDING)
        for booking in pending:
            process_refund(booking)
        self.stdout.write(f"Refunds still pending: {pending.all().count()}")
