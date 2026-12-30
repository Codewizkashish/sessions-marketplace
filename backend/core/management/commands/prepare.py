from django.core.management import call_command
from django.core.management.base import BaseCommand

from config.settings import env_bool


class Command(BaseCommand):
    help = "Everything needed before the server starts. Safe to repeat."

    def handle(self, *args, **options):
        # One process instead of four: starting Django is slow on small servers.
        call_command("migrate", interactive=False)
        call_command("ensure_bucket")
        call_command("retry_refunds")
        if env_bool("SEED_DEMO_DATA"):
            call_command("seed_demo")
