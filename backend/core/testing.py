from datetime import timedelta
from io import BytesIO

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient, APITestCase

from accounts.models import User
from catalog.models import Session

TEST_STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.InMemoryStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
RAZORPAY = {
    "RAZORPAY_KEY_ID": "rzp_test_x",
    "RAZORPAY_KEY_SECRET": "secret",
    "RAZORPAY_WEBHOOK_SECRET": "hooksecret",
}


def make_user(name, role="user"):
    return User.objects.create_user(f"{name}@example.com", name=name, role=role)


def client_for(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


def make_session(creator, **extra):
    values = {
        "title": "Sit", "description": "Quiet", "category": "meditation", "capacity": 2,
        "duration_minutes": 60, "starts_at": timezone.now() + timedelta(days=1),
    }
    return Session.objects.create(creator=creator, **{**values, **extra})


def png(size=(20, 20), name="a.png"):
    buffer = BytesIO()
    Image.new("RGB", size, "teal").save(buffer, "PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), "image/png")


@override_settings(STORAGES=TEST_STORAGES)
class BaseTest(APITestCase):
    def setUp(self):
        cache.clear()
        self.creator = make_user("creator", "creator")
        self.user = make_user("user")
        self.as_creator, self.as_user = client_for(self.creator), client_for(self.user)
