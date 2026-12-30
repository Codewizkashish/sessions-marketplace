"""Small client for the parts of the Razorpay REST API this app uses."""

import hashlib
import hmac
import logging

import requests
from django.conf import settings

from core.exceptions import PaymentGatewayError

API = "https://api.razorpay.com/v1"
logger = logging.getLogger(__name__)


def is_configured():
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


def _call(method, path, payload=None):
    try:
        response = requests.request(
            method,
            f"{API}{path}",
            json=payload,
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            timeout=10,
        )
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        # Razorpay explains a refusal in the body, which the exception leaves out.
        reply = getattr(exc, "response", None)
        detail = reply.text[:500] if reply is not None else exc
        logger.warning("Razorpay %s %s failed: %s", method, path, detail)
        raise PaymentGatewayError from exc


def create_order(amount_paise, receipt):
    payload = {"amount": amount_paise, "currency": "INR", "receipt": receipt}
    return _call("POST", "/orders", payload)["id"]


def fetch_payment(payment_id):
    return _call("GET", f"/payments/{payment_id}")


def capture(payment_id, amount_paise):
    payload = {"amount": amount_paise, "currency": "INR"}
    return _call("POST", f"/payments/{payment_id}/capture", payload)


def refund(payment_id):
    """Refund the full amount. Safe to repeat: an earlier refund is detected."""
    if fetch_payment(payment_id).get("status") != "refunded":
        _call("POST", f"/payments/{payment_id}/refund", {})


def _matches(secret, message, signature):
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), str(signature).encode())


def checkout_signature_is_valid(order_id, payment_id, signature):
    message = f"{order_id}|{payment_id}".encode()
    return _matches(settings.RAZORPAY_KEY_SECRET, message, signature)


def webhook_signature_is_valid(body, signature):
    return _matches(settings.RAZORPAY_WEBHOOK_SECRET, body, signature)
