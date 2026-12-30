import uuid
from io import BytesIO

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageOps
from rest_framework import serializers

ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
MAX_PIXELS = 25_000_000  # keeps decoding within a 512 MB server


def clean_image(upload, max_size):
    """Validate an upload and re-encode it as WebP.

    Re-encoding strips metadata (such as GPS position) and guarantees that what
    we serve publicly really is an image, whatever the client sent.
    """
    if upload.size > settings.MAX_IMAGE_BYTES:
        raise serializers.ValidationError("Images can be at most 5 MB.")
    try:
        upload.seek(0)
        image = Image.open(upload, formats=ALLOWED_FORMATS)
        if image.width * image.height > MAX_PIXELS:
            raise serializers.ValidationError("This image has too many pixels.")
        image = ImageOps.exif_transpose(image).convert("RGB")
    except serializers.ValidationError:
        raise
    except Exception as exc:
        raise serializers.ValidationError("Upload a JPEG, PNG or WebP image.") from exc
    image.thumbnail(max_size)
    buffer = BytesIO()
    image.save(buffer, "WEBP", quality=85)
    return ContentFile(buffer.getvalue(), name=f"{uuid.uuid4().hex}.webp")
