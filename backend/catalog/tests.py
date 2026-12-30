from datetime import timedelta

from django.utils import timezone

from bookings.models import Booking
from catalog.models import Session
from core.testing import BaseTest, client_for, make_session, make_user, png


def payload(**extra):
    return {
        "title": "Dawn sit", "description": "Quiet", "category": "meditation", "price": "0",
        "starts_at": (timezone.now() + timedelta(days=2)).isoformat(),
        "duration_minutes": 30, "capacity": 5, **extra,
    }


class CatalogTests(BaseTest):
    def test_lists_only_upcoming_published(self):
        shown = make_session(self.creator)
        make_session(self.creator, status="draft")
        make_session(self.creator, status="cancelled")
        make_session(self.creator, starts_at=timezone.now() - timedelta(hours=1))
        response = self.client.get("/api/sessions/")
        self.assertEqual([s["id"] for s in response.data["results"]], [shown.id])
        self.assertEqual(response.data["results"][0]["seats_left"], 2)
        self.assertNotIn("example.com", str(response.data))

    def test_filters(self):
        yoga = make_session(self.creator, category="yoga", price=100, title="Flow")
        free = make_session(self.creator, title="Free sit")
        for query, expected in [("category=yoga", yoga), ("price=free", free), ("search=flow", yoga)]:
            ids = [s["id"] for s in self.client.get(f"/api/sessions/?{query}").data["results"]]
            self.assertEqual(ids, [expected.id], query)
        self.assertEqual(self.client.get("/api/sessions/?category=nope").status_code, 400)

    def test_draft_detail_is_hidden(self):
        draft = make_session(self.creator, status="draft")
        self.assertEqual(self.client.get(f"/api/sessions/{draft.id}/").status_code, 404)

    def test_meeting_link_only_for_booked_people(self):
        session = make_session(self.creator, meeting_url="https://meet.test/x")
        url = f"/api/sessions/{session.id}/"
        self.assertEqual(self.client.get(url).data["meeting_url"], "")
        self.assertEqual(self.as_user.get(url).data["meeting_url"], "")
        self.as_user.post("/api/bookings/", {"session": session.id}, format="json")
        self.assertEqual(self.as_user.get(url).data["meeting_url"], "https://meet.test/x")
        self.assertEqual(self.as_user.get(url).data["my_booking"]["status"], "confirmed")


class CreatorSessionTests(BaseTest):
    url = "/api/creator/sessions/"

    def test_roles_are_enforced(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
        for path in (self.url, "/api/creator/bookings/", "/api/creator/stats/"):
            self.assertEqual(self.as_user.get(path).status_code, 403, path)
        self.assertEqual(self.as_user.post(self.url, payload(), format="json").status_code, 403)

    def test_full_crud(self):
        response = self.as_creator.post(self.url, payload(image=png()), format="multipart")
        self.assertEqual(response.status_code, 201, response.data)
        self.assertTrue(response.data["image_url"].endswith(".webp"))
        url = f"{self.url}{response.data['id']}/"
        self.assertEqual(self.as_creator.get(url).data["title"], "Dawn sit")
        changed = self.as_creator.patch(url, {"title": "Dusk sit"}, format="json")
        self.assertEqual(changed.data["title"], "Dusk sit")
        self.assertEqual(self.as_creator.delete(url).status_code, 204)
        self.assertFalse(Session.objects.exists())

    def test_creators_cannot_touch_each_others_sessions(self):
        url = f"{self.url}{make_session(self.creator).id}/"
        other = client_for(make_user("other", "creator"))
        self.assertEqual(other.get(url).status_code, 404)
        self.assertEqual(other.patch(url, {"title": "x"}, format="json").status_code, 404)
        self.assertEqual(other.delete(url).status_code, 404)
        self.assertEqual(other.post(f"{url}cancel/").status_code, 404)

    def test_validation(self):
        past = (timezone.now() - timedelta(days=1)).isoformat()
        for bad in ({"starts_at": past}, {"price": "-1"}, {"price": "0.5"}, {"capacity": 0},
                    {"status": "cancelled"}, {"category": "x"}, {"title": ""}):
            response = self.as_creator.post(self.url, payload(**bad), format="json")
            self.assertEqual(response.status_code, 400, bad)
            self.assertIn(next(iter(bad)), response.data)

    def test_booked_session_rules(self):
        session = make_session(self.creator)
        for name in ("a", "b"):
            Booking.objects.create(user=make_user(name), session=session, amount=0,
                                   status="confirmed", payment_status="not_required")
        url = f"{self.url}{session.id}/"
        self.assertEqual(self.as_creator.patch(url, {"capacity": 1}, format="json").status_code, 400)
        self.assertEqual(self.as_creator.patch(url, {"status": "draft"}, format="json").status_code, 400)
        self.assertEqual(self.as_creator.delete(url).status_code, 409)
        self.assertEqual(self.as_creator.post(f"{url}cancel/").data["status"], "cancelled")
        self.assertEqual(Booking.objects.filter(status="cancelled").count(), 2)
        self.assertEqual(self.as_creator.patch(url, {"title": "x"}, format="json").status_code, 409)

    def test_can_delete_is_false_once_anyone_has_booked(self):
        session = make_session(self.creator)
        url = f"{self.url}{session.id}/"
        self.assertTrue(self.as_creator.get(url).data["can_delete"])
        Booking.objects.create(user=self.user, session=session, amount=0,
                               status="cancelled", payment_status="not_required")
        self.assertFalse(self.as_creator.get(url).data["can_delete"])
        self.assertEqual(self.as_creator.delete(url).status_code, 409)
        self.assertEqual(self.as_creator.post(f"{url}cancel/").status_code, 200)

    def test_stats_and_booking_overview(self):
        session = make_session(self.creator)
        Booking.objects.create(user=self.user, session=session, amount=250,
                               status="confirmed", payment_status="paid")
        stats = self.as_creator.get("/api/creator/stats/").data
        self.assertEqual((stats["confirmed_bookings"], stats["revenue"]), (1, "250.00"))
        rows = self.as_creator.get(f"/api/creator/bookings/?session={session.id}").data["results"]
        self.assertEqual(rows[0]["attendee_email"], "user@example.com")
