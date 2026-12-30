from pathlib import Path
from tempfile import TemporaryDirectory

from django.middleware.security import SecurityMiddleware
from django.test import RequestFactory, SimpleTestCase, override_settings

from .views import frontend


class FrontendPageTests(SimpleTestCase):
    def test_payment_window_stays_connected_to_the_page(self):
        with TemporaryDirectory() as folder, override_settings(FRONTEND_DIR=folder):
            Path(folder, "index.html").write_text("<p>app</p>")
            page = SecurityMiddleware(frontend)(RequestFactory().get("/sessions/1"))
        self.assertEqual(page["Cross-Origin-Opener-Policy"], "same-origin-allow-popups")
