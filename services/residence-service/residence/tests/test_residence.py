from rest_framework.test import APITestCase

from iqama_common.testing import RoleClientMixin
from residence.models import ResidenceRequest

URL = "/api/v1/residence/requests/"


class Base(RoleClientMixin, APITestCase):
    def submit(self, user_id=1, **overrides):
        self.as_student(user_id)
        data = {"request_type": "MAINTENANCE", "category": "PLUMBING", "area": "ROOM", "block": "B", "room": "214",
                "title": "Leaking tap", "description": "The bathroom tap leaks", "status": "RESOLVED"}
        data.update(overrides)
        res = self.client.post(URL, data)
        self.assertEqual(res.status_code, 201, res.data)
        return res.data

    def move(self, req_id, status_value, comment=""):
        self.as_admin()
        return self.client.post(f"{URL}{req_id}/status/", {"status": status_value, "comment": comment})


class SubmitTests(Base):
    def test_submit_gets_reference_status_and_history(self):
        req = self.submit()
        self.assertTrue(req["reference"].startswith("RES-"))
        self.assertEqual(req["status"], "NEW")  # student cannot choose the status
        self.assertEqual(len(req["history"]), 1)
        self.assertEqual(req["history"][0]["new_status"], "NEW")

    def test_validation(self):
        self.as_student()
        res = self.client.post(URL, {"request_type": "MAINTENANCE"})
        self.assertEqual(res.status_code, 400)
        self.assertIn("title", res.data["error"]["details"])
        res = self.client.post(URL, {"request_type": "MAINTENANCE", "category": "PLUMBING", "area": "ROOM",
                                     "title": "t", "description": "d"})
        self.assertIn("room", res.data["error"]["details"])

    def test_administrative_extension_categories(self):
        self.submit(request_type="ADMINISTRATIVE", category="CERTIFICATE", area="ROOM", room="1")
        self.as_student()
        res = self.client.post(URL, {"request_type": "ADMINISTRATIVE", "category": "PLUMBING", "title": "t", "description": "d"})
        self.assertEqual(res.status_code, 400)

    def test_shared_area_needs_no_room(self):
        req = self.submit(area="SHARED", room="", category="CLEANING", request_type="COMPLAINT")
        self.assertEqual(req["area"], "SHARED")

    def test_employers_cannot_submit(self):
        self.as_employer()
        self.assertEqual(self.client.post(URL, {}).status_code, 403)


class OwnershipTests(Base):
    def test_student_sees_only_own(self):
        mine = self.submit(1)
        self.submit(2)
        self.as_student(1)
        self.assertEqual(self.client.get(URL).data["count"], 1)
        other = ResidenceRequest.objects.get(student_id=2)
        self.assertEqual(self.client.get(f"{URL}{other.pk}/").status_code, 404)
        self.assertEqual(self.client.get(f"{URL}{mine['id']}/").status_code, 200)

    def test_student_cannot_change_status(self):
        req = self.submit()
        self.as_student(1)
        self.assertEqual(self.client.post(f"{URL}{req['id']}/status/", {"status": "RESOLVED"}).status_code, 403)


class WorkflowTests(Base):
    def test_full_workflow_with_history(self):
        req = self.submit()
        self.assertEqual(self.move(req["id"], "IN_PROGRESS", "Plumber on Monday").data["status"], "IN_PROGRESS")
        res = self.move(req["id"], "RESOLVED", "Fixed")
        self.assertEqual(res.data["status"], "RESOLVED")
        self.assertEqual([h["new_status"] for h in res.data["history"]], ["NEW", "IN_PROGRESS", "RESOLVED"])
        self.assertEqual(res.data["history"][1]["old_status"], "NEW")
        self.as_student(1)
        self.assertEqual(self.client.get(f"{URL}{req['id']}/").data["history"][2]["comment"], "Fixed")

    def test_forbidden_transitions(self):
        req = self.submit()
        self.assertEqual(self.move(req["id"], "RESOLVED").status_code, 409)  # NEW -> RESOLVED
        self.move(req["id"], "IN_PROGRESS")
        self.move(req["id"], "RESOLVED")
        self.assertEqual(self.move(req["id"], "NEW").status_code, 409)  # final state

    def test_reject_requires_comment(self):
        req = self.submit()
        self.assertEqual(self.move(req["id"], "REJECTED").status_code, 400)
        self.assertEqual(self.move(req["id"], "REJECTED", "Duplicate of RES-1").data["status"], "REJECTED")

    def test_admin_filters_and_summary(self):
        self.submit(1)
        self.submit(2, request_type="COMPLAINT", category="NOISE", area="SHARED", room="")
        self.as_admin()
        self.assertEqual(self.client.get(f"{URL}?request_type=COMPLAINT").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}summary/").data["by_status"], {"NEW": 2})
        self.assertEqual(self.client.get(f"{URL}{ResidenceRequest.objects.first().pk}/").data["allowed_transitions"],
                         ["IN_PROGRESS", "REJECTED"])

    def test_purge(self):
        self.submit(1)
        self.as_service()
        self.assertEqual(self.client.delete("/internal/v1/users/1/data/").data["deleted_requests"], 1)
