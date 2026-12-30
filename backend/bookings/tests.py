import hashlib
import hmac
import json
import threading
from datetime import timedelta
from io import StringIO

import responses
from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from bookings.models import Booking
from bookings.services import book
from core.exceptions import Conflict
from core.testing import RAZORPAY, BaseTest, client_for, make_session, make_user

API = "https://api.razorpay.com/v1"


class FreeBookingTests(BaseTest):
    def book(self, client, session):
        return client.post("/api/bookings/", {"session": session.id}, format="json")

    def test_book_list_cancel_and_rebook(self):
        session = make_session(self.creator)
        self.assertEqual(self.book(self.client, session).status_code, 401)
        response = self.book(self.as_user, session)
        self.assertEqual(response.status_code, 201)
        self.assertIsNone(response.data["checkout"])
        self.assertEqual(self.book(self.as_user, session).status_code, 409)
        booking_id = response.data["booking"]["id"]
        self.assertEqual(self.as_user.get("/api/bookings/?when=active").data["count"], 1)
        self.assertEqual(self.as_user.get("/api/bookings/?when=past").data["count"], 0)
        self.assertEqual(self.as_user.post(f"/api/bookings/{booking_id}/cancel/").status_code, 200)
        self.assertEqual(self.as_user.post(f"/api/bookings/{booking_id}/cancel/").status_code, 409)
        self.assertEqual(self.as_user.get("/api/bookings/?when=past").data["count"], 1)
        self.assertEqual(self.book(self.as_user, session).status_code, 201)

    def test_unbookable_sessions(self):
        cases = [
            (make_session(self.creator, starts_at=timezone.now() - timedelta(minutes=1)), 409),
            (make_session(self.creator, status="cancelled"), 409),
            (make_session(self.creator, status="draft"), 404),
            (make_session(self.creator, price=10), 409),  # payments not configured
        ]
        for session, code in cases:
            self.assertEqual(self.book(self.as_user, session).status_code, code)
        self.assertEqual(self.book(self.as_creator, cases[0][0]).status_code, 400)
        self.assertEqual(Booking.objects.count(), 0)

    def test_full_session(self):
        session = make_session(self.creator, capacity=1)
        self.book(self.as_user, session)
        self.assertEqual(self.book(client_for(make_user("late")), session).status_code, 409)

    def test_other_peoples_bookings_are_private(self):
        booking_id = self.book(self.as_user, make_session(self.creator)).data["booking"]["id"]
        other = client_for(make_user("other"))
        self.assertEqual(other.get(f"/api/bookings/{booking_id}/").status_code, 404)
        self.assertEqual(other.post(f"/api/bookings/{booking_id}/cancel/").status_code, 404)

    def test_booking_is_rate_limited(self):
        session = make_session(self.creator)
        codes = [self.book(self.as_user, session).status_code for _ in range(16)]
        self.assertEqual(codes[-1], 429)
        self.assertEqual(self.as_user.get("/api/bookings/").status_code, 200)


@override_settings(**RAZORPAY)
class PaymentTests(BaseTest):
    def setUp(self):
        super().setUp()
        self.session = make_session(self.creator, price=250, capacity=1)
        mock = responses.RequestsMock(assert_all_requests_are_fired=False)
        mock.start()
        self.addCleanup(mock.stop)
        self.http = mock
        mock.post(f"{API}/orders", json={"id": "order_1"})
        mock.post(f"{API}/payments/pay_1/refund", json={"id": "rfnd_1"})

    def payment(self, **extra):
        data = {"id": "pay_1", "order_id": "order_1", "amount": 25000, "currency": "INR",
                "status": "captured", **extra}
        self.http.upsert("GET", f"{API}/payments/pay_1", json=data)
        return data

    def start(self):
        response = self.as_user.post("/api/bookings/", {"session": self.session.id}, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertEqual(response.data["checkout"]["amount"], 25000)
        return Booking.objects.get(pk=response.data["booking"]["id"])

    def verify(self, booking, signature=None):
        signature = signature or hmac.new(b"secret", b"order_1|pay_1", hashlib.sha256).hexdigest()
        return self.as_user.post(
            f"/api/bookings/{booking.id}/verify-payment/",
            {"razorpay_payment_id": "pay_1", "razorpay_signature": signature}, format="json")

    def webhook(self, payment, secret=b"hooksecret"):
        body = json.dumps({"event": "payment.captured", "payload": {"payment": {"entity": payment}}})
        signature = hmac.new(secret, body.encode(), hashlib.sha256).hexdigest()
        return self.client.post("/api/payments/webhook/", body, content_type="application/json",
                                headers={"X-Razorpay-Signature": signature})

    def refunds(self):
        return [c for c in self.http.calls if c.request.url.endswith("/refund")]

    def test_pay_then_webhook_then_cancel_refunds_once(self):
        payment = self.payment()
        booking = self.start()
        self.assertEqual(self.verify(booking).data["status"], "confirmed")
        self.assertEqual(self.webhook(payment).status_code, 200)
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.payment_status), ("confirmed", "paid"))
        response = self.as_user.post(f"/api/bookings/{booking.id}/cancel/")
        self.assertEqual(response.data["payment_status"], "refunded")
        self.assertEqual(len(self.refunds()), 1)

    def test_forged_signatures_and_mismatched_amount(self):
        payment = self.payment(amount=100)
        booking = self.start()
        self.assertEqual(self.verify(booking, "0" * 64).status_code, 400)
        self.assertEqual(self.webhook(payment, b"wrong").status_code, 400)
        self.assertEqual(self.verify(booking).status_code, 400)
        booking.refresh_from_db()
        self.assertEqual(booking.status, "pending")

    def test_authorized_payment_is_captured(self):
        payment = self.payment(status="authorized")
        self.http.post(f"{API}/payments/pay_1/capture", json={**payment, "status": "captured"})
        self.assertEqual(self.verify(self.start()).data["status"], "confirmed")

    def test_hold_blocks_others_then_expires_and_late_payment_is_refunded(self):
        booking = self.start()
        other = client_for(make_user("other"))
        data = {"session": self.session.id}
        self.assertEqual(other.post("/api/bookings/", data, format="json").status_code, 409)
        Booking.objects.update(hold_expires_at=timezone.now() - timedelta(minutes=1))
        self.http.upsert("POST", f"{API}/orders", json={"id": "order_2"})
        self.assertEqual(other.post("/api/bookings/", data, format="json").status_code, 201)
        self.assertEqual(self.webhook(self.payment()).status_code, 200)
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.payment_status), ("cancelled", "refunded"))

    def test_reopening_checkout_reuses_order(self):
        self.assertEqual(self.start().id, self.start().id)
        self.assertEqual(len(self.http.calls), 1)

    def test_price_change_starts_a_new_checkout(self):
        first = self.start()
        self.session.price = 300
        self.session.save()
        response = self.as_user.post("/api/bookings/", {"session": self.session.id}, format="json")
        self.assertEqual(response.data["checkout"]["amount"], 30000)
        self.assertNotEqual(response.data["booking"]["id"], first.id)

    def test_gateway_failure_releases_seat(self):
        self.http.upsert("POST", f"{API}/orders", status=500)
        response = self.as_user.post("/api/bookings/", {"session": self.session.id}, format="json")
        self.assertEqual(response.status_code, 502)
        self.assertFalse(Booking.objects.active().exists())

    def test_creator_cancelling_refunds_and_failed_refund_is_retried(self):
        from django.core.management import call_command

        self.payment()
        booking = self.start()
        self.verify(booking)
        self.http.upsert("POST", f"{API}/payments/pay_1/refund", status=400, body="low balance")
        with self.assertLogs("bookings.razorpay", "WARNING") as logs:
            self.as_creator.post(f"/api/creator/sessions/{self.session.id}/cancel/")
        self.assertIn("low balance", logs.output[0])
        booking.refresh_from_db()
        self.assertEqual((booking.status, booking.payment_status), ("cancelled", "refund_pending"))
        self.http.upsert("POST", f"{API}/payments/pay_1/refund", json={})
        output = StringIO()
        call_command("retry_refunds", stdout=output)
        self.assertIn("still pending: 0", output.getvalue())
        booking.refresh_from_db()
        self.assertEqual(booking.payment_status, "refunded")


class ConcurrencyTests(TransactionTestCase):
    def test_simultaneous_bookings_never_oversell(self):
        session = make_session(make_user("c", "creator"), capacity=3)
        users = [make_user(f"u{i}") for i in range(10)]
        barrier, results = threading.Barrier(10), []

        def attempt(user):
            try:
                barrier.wait()
                book(user, session.id)
                results.append("ok")
            except Conflict:
                results.append("full")
            finally:
                connection.close()

        threads = [threading.Thread(target=attempt, args=(u,)) for u in users]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual((results.count("ok"), results.count("full")), (3, 7))
        self.assertEqual(session.bookings.count(), 3)
