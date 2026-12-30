from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.demo import demo_user
from bookings.models import Booking
from catalog.models import Session

# title, category, price, days from now, minutes, capacity, location, description
SESSIONS = [
    ("Morning stillness for beginners", "meditation", 0, 2, 45, 30, "Online",
     "A guided sit for people who have never meditated, or stopped and want to begin again.\n\n"
     "We start with posture, spend twenty minutes following the breath, and finish with questions."),
    ("Slow Hatha for stiff backs", "yoga", 299, 3, 60, 15, "Online",
     "Gentle floor-based yoga for anyone who sits at a desk all day.\n\n"
     "Bring a mat and two cushions. Every posture has an easier version."),
    ("Pranayama: the four-count breath", "breathwork", 149, 4, 40, 20, "Online",
     "Learn one breathing pattern well enough to use it on your own.\n\n"
     "Not suitable during pregnancy or if you have uncontrolled blood pressure."),
    ("Singing bowls at dusk", "sound", 499, 5, 75, 12, "Cubbon Park, Bengaluru",
     "Lie down, close your eyes and listen. Seven bronze bowls, played live outdoors.\n\n"
     "Mats are provided. We move under the pavilion if it rains."),
    ("Reading the Gita in plain words", "wisdom", 0, 6, 90, 50, "Online",
     "One chapter a week, read aloud and discussed without jargon.\n\n"
     "This week is chapter two. No background needed."),
    ("Yoga nidra for deep rest", "meditation", 199, 8, 50, 25, "Online",
     "A lying-down practice that takes you to the edge of sleep and keeps you there.\n\n"
     "Best done in a dark, quiet room."),
]


class Command(BaseCommand):
    help = "Create demo sessions. Does nothing while upcoming demo sessions exist."

    @transaction.atomic
    def handle(self, *args, **options):
        creator, seeker = demo_user("creator"), demo_user("user")
        if creator.sessions.bookable().exists():
            self.stdout.write("Demo sessions already exist.")
            return
        base = timezone.now().replace(minute=30, second=0, microsecond=0)
        for title, category, price, days, minutes, capacity, location, text in SESSIONS:
            Session.objects.create(
                creator=creator, title=title, category=category, price=price,
                starts_at=base + timedelta(days=days), duration_minutes=minutes,
                capacity=capacity, location=location, description=text,
                meeting_url="https://meet.example.com/demo" if location == "Online" else "",
            )
        if not seeker.bookings.exists():
            past = Session.objects.create(
                creator=creator, title="Full moon group sit", category="meditation",
                starts_at=base - timedelta(days=5), duration_minutes=60, capacity=20,
                description="An hour of shared silence.",
            )
            Booking.objects.create(
                user=seeker, session=past, amount=0,
                status=Booking.Status.CONFIRMED, payment_status=Booking.Payment.NOT_REQUIRED,
            )
        self.stdout.write("Demo sessions created.")
