from datetime import timedelta

from django.db import IntegrityError
from django.utils import timezone
from rest_framework.test import APITestCase

from events.models import Event, EventRegistration
from iqama_common.testing import RoleClientMixin

URL = "/api/v1/events/"


class Base(RoleClientMixin, APITestCase):
    def event(self, publish=True, **overrides):
        self.as_admin()
        start = timezone.now() + timedelta(days=3)
        data = {"title": "Football tournament", "description": "Inter-block", "place": "Stadium", "category": "SPORT",
                "organizer": "Sports club", "start_at": start.isoformat(),
                "end_at": (start + timedelta(hours=3)).isoformat(), "capacity": 2}
        data.update(overrides)
        res = self.client.post(URL, data)
        self.assertEqual(res.status_code, 201, res.data)
        if publish:
            res = self.client.post(f"{URL}{res.data['id']}/publish/")
        return res.data

    def register(self, event_id, user_id=1):
        self.as_student(user_id)
        return self.client.post(f"{URL}{event_id}/register/")


class AdminTests(Base):
    def test_students_cannot_create(self):
        self.as_student()
        self.assertEqual(self.client.post(URL, {"title": "x"}).status_code, 403)

    def test_end_before_start(self):
        self.as_admin()
        start = timezone.now() + timedelta(days=1)
        res = self.client.post(URL, {"title": "t", "description": "d", "place": "p", "category": "SOCIAL",
                                     "start_at": start.isoformat(), "end_at": (start - timedelta(hours=1)).isoformat()})
        self.assertEqual(res.status_code, 400)
        self.assertIn("end_at", res.data["error"]["details"])

    def test_draft_hidden_until_published(self):
        ev = self.event(publish=False)
        self.as_student()
        self.assertEqual(self.client.get(URL).data["count"], 0)
        self.as_admin()
        self.client.post(f"{URL}{ev['id']}/publish/")
        self.as_student()
        self.assertEqual(self.client.get(URL).data["count"], 1)

    def test_capacity_not_below_registrations(self):
        ev = self.event()
        self.register(ev["id"], 1)
        self.register(ev["id"], 2)
        self.as_admin()
        res = self.client.patch(f"{URL}{ev['id']}/", {"capacity": 1})
        self.assertEqual(res.status_code, 400)

    def test_cancel_keeps_registrations_and_participants_list(self):
        ev = self.event()
        self.register(ev["id"], 1)
        self.as_admin()
        self.assertEqual(self.client.delete(f"{URL}{ev['id']}/").status_code, 409)
        self.assertEqual(self.client.post(f"{URL}{ev['id']}/cancel/", {"reason": "Rain"}).data["status"], "CANCELLED")
        participants = self.client.get(f"{URL}{ev['id']}/registrations/").data
        self.assertEqual(len(participants), 1)
        self.as_student(1)
        self.assertEqual(self.client.get(f"{URL}{ev['id']}/").data["status"], "CANCELLED")
        self.assertEqual(self.client.get(f"{URL}{ev['id']}/registrations/").status_code, 403)


class RegistrationTests(Base):
    def test_register_once(self):
        ev = self.event()
        res = self.register(ev["id"])
        self.assertEqual(res.status_code, 201)
        dup = self.register(ev["id"])
        self.assertEqual(dup.status_code, 409)
        self.assertEqual(dup.data["error"]["message"], "You are already registered.")
        detail = self.client.get(f"{URL}{ev['id']}/").data
        self.assertEqual(detail["my_registration_status"], "REGISTERED")
        self.assertEqual(detail["remaining_places"], 1)

    def test_database_constraint(self):
        ev = Event.objects.create(title="t", description="d", place="p", category="SOCIAL", created_by_id=1,
                                  start_at=timezone.now() + timedelta(days=1), end_at=timezone.now() + timedelta(days=2))
        EventRegistration.objects.create(event=ev, student_id=1, student_name="a")
        with self.assertRaises(IntegrityError):
            EventRegistration.objects.create(event=ev, student_id=1, student_name="a")

    def test_full_event(self):
        ev = self.event()
        self.register(ev["id"], 1)
        self.register(ev["id"], 2)
        res = self.register(ev["id"], 3)
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data["error"]["message"], "This event is full.")

    def test_cancel_then_reregister_reuses_row(self):
        ev = self.event()
        first = self.register(ev["id"]).data
        self.assertEqual(self.client.post(f"{URL}{ev['id']}/cancel-registration/").data["status"], "CANCELLED")
        self.assertEqual(self.client.get(f"{URL}{ev['id']}/").data["remaining_places"], 2)
        self.assertEqual(self.register(ev["id"]).data["id"], first["id"])
        self.assertEqual(EventRegistration.objects.count(), 1)

    def test_past_and_cancelled_refused(self):
        ev = self.event()
        Event.objects.filter(pk=ev["id"]).update(start_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(self.register(ev["id"]).data["error"]["message"], "This event has already started.")
        ev2 = self.event()
        self.as_admin()
        self.client.post(f"{URL}{ev2['id']}/cancel/")
        self.assertEqual(self.register(ev2["id"]).status_code, 409)

    def test_admin_and_employer_cannot_register(self):
        ev = self.event()
        self.as_employer()
        self.assertEqual(self.client.post(f"{URL}{ev['id']}/register/").status_code, 403)

    def test_my_registrations_and_filters(self):
        ev = self.event()
        self.event(title="Chess workshop", category="WORKSHOP")
        self.register(ev["id"], 1)
        self.as_student(1)
        mine = self.client.get(f"{URL}my-registrations/").data
        self.assertEqual(mine["count"], 1)
        self.assertEqual(mine["results"][0]["event_title"], "Football tournament")
        self.assertEqual(self.client.get(f"{URL}?category=WORKSHOP").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?when=upcoming").data["count"], 2)
        self.assertEqual(self.client.get(f"{URL}?when=past").data["count"], 0)
        self.assertEqual(self.client.get(f"{URL}?search=chess").data["count"], 1)

    def test_purge(self):
        ev = self.event()
        self.register(ev["id"], 1)
        self.as_service()
        self.assertEqual(self.client.delete("/internal/v1/users/1/data/").data["deleted_registrations"], 1)
