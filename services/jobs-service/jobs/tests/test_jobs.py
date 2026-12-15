from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase

from iqama_common.testing import RoleClientMixin
from jobs.models import JobApplication, JobOffer

URL = "/api/v1/jobs/offers/"
APPS = "/api/v1/jobs/applications/"


class Base(RoleClientMixin, APITestCase):
    def offer_data(self, **overrides):
        data = {"title": "Barista", "company_name": "Café Central", "description": "Weekend shifts",
                "location": "Boumerdes", "contract_type": "PART_TIME", "how_to_apply": "jobs@cafe.dz",
                "deadline": str(timezone.localdate() + timedelta(days=10))}
        data.update(overrides)
        return data

    def admin_offer(self, publish=True, **overrides):
        self.as_admin()
        offer = self.client.post(URL, self.offer_data(**overrides)).data
        if publish:
            offer = self.client.post(f"{URL}{offer['id']}/publish/").data
        return offer


class AdminOfferTests(Base):
    def test_students_cannot_create(self):
        self.as_student()
        self.assertEqual(self.client.post(URL, self.offer_data()).status_code, 403)

    def test_draft_invisible_until_published(self):
        offer = self.admin_offer(publish=False)
        self.assertEqual(offer["status"], "DRAFT")
        self.as_student()
        self.assertEqual(self.client.get(URL).data["count"], 0)
        self.assertEqual(self.client.get(f"{URL}{offer['id']}/").status_code, 404)
        self.as_admin()
        self.client.post(f"{URL}{offer['id']}/publish/")
        self.as_student()
        self.assertEqual(self.client.get(URL).data["count"], 1)

    def test_how_to_apply_required_without_applications(self):
        self.as_admin()
        res = self.client.post(URL, self.offer_data(how_to_apply=""))
        self.assertEqual(res.status_code, 400)
        self.assertIn("how_to_apply", res.data["error"]["details"])

    def test_past_deadline_shown_closed(self):
        offer = self.admin_offer()
        JobOffer.objects.filter(pk=offer["id"]).update(deadline=timezone.localdate() - timedelta(days=1))
        self.as_student()
        self.assertTrue(self.client.get(f"{URL}{offer['id']}/").data["is_closed"])
        self.assertEqual(self.client.get(f"{URL}?open=true").data["count"], 0)

    def test_archive_and_filters(self):
        offer = self.admin_offer()
        self.admin_offer(title="Tutor", contract_type="FREELANCE")
        self.as_student()
        self.assertEqual(self.client.get(f"{URL}?contract_type=FREELANCE").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?search=barista").data["count"], 1)
        self.as_admin()
        self.assertEqual(self.client.post(f"{URL}{offer['id']}/archive/").data["status"], "ARCHIVED")
        self.as_student()
        self.assertEqual(self.client.get(URL).data["count"], 1)


class EmployerWorkflowTests(Base):
    def test_employer_offer_requires_admin_approval(self):
        self.as_employer(50, company="Café Central")
        res = self.client.post(URL, self.offer_data(company_name="Fake Corp"))
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["company_name"], "Café Central")
        offer_id = res.data["id"]
        self.assertEqual(self.client.post(f"{URL}{offer_id}/publish/").status_code, 403)
        self.assertEqual(self.client.post(f"{URL}{offer_id}/submit/").data["status"], "PENDING_REVIEW")

        self.as_admin()
        self.assertEqual(self.client.post(f"{URL}{offer_id}/reject/", {}).status_code, 409)
        self.assertEqual(self.client.post(f"{URL}{offer_id}/reject/", {"note": "Add salary"}).data["status"], "DRAFT")
        self.as_employer(50)
        self.client.post(f"{URL}{offer_id}/submit/")
        self.as_admin()
        self.assertEqual(self.client.post(f"{URL}{offer_id}/publish/").data["status"], "PUBLISHED")

        self.as_employer(50)
        edited = self.client.patch(f"{URL}{offer_id}/", {"salary_info": "300 DA/h"}).data
        self.assertEqual(edited["status"], "PENDING_REVIEW")

    def test_employer_does_not_need_to_send_company_name(self):
        self.as_employer(50, company="Café Central")
        data = self.offer_data()
        data.pop("company_name")
        res = self.client.post(URL, data)
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["company_name"], "Café Central")
        self.as_admin()
        data.pop("company_name", None)
        self.assertEqual(self.client.post(URL, data).status_code, 400)

    def test_employer_cannot_touch_others_offers(self):
        offer = self.admin_offer()
        self.as_employer(51)
        self.assertEqual(self.client.patch(f"{URL}{offer['id']}/", {"title": "x"}).status_code, 403)
        self.assertEqual(self.client.post(f"{URL}{offer['id']}/archive/").status_code, 403)


class ApplicationTests(Base):
    def setUp(self):
        self.as_employer(50)
        offer = self.client.post(URL, self.offer_data(accepts_applications=True, how_to_apply="")).data
        self.client.post(f"{URL}{offer['id']}/submit/")
        self.as_admin()
        self.offer = self.client.post(f"{URL}{offer['id']}/publish/").data

    def apply(self, user_id=1):
        self.as_student(user_id, name="Sami Test", email="sami@iqama.test")
        return self.client.post(f"{URL}{self.offer['id']}/apply/", {"message": "I am motivated", "contact_phone": "0555"})

    def test_apply_once(self):
        res = self.apply()
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["student_email"], "sami@iqama.test")
        self.assertEqual(self.apply().status_code, 409)
        self.assertEqual(self.client.get(f"{URL}{self.offer['id']}/").data["my_application_status"], "SUBMITTED")

    def test_withdraw_then_reapply_reuses_record(self):
        app_id = self.apply().data["id"]
        self.assertEqual(self.client.post(f"{APPS}{app_id}/withdraw/").data["status"], "WITHDRAWN")
        self.assertEqual(self.apply().data["id"], app_id)
        self.assertEqual(JobApplication.objects.count(), 1)

    def test_employer_sees_and_decides_only_own(self):
        app_id = self.apply().data["id"]
        self.as_employer(51)
        self.assertEqual(self.client.get(APPS).data["count"], 0)
        self.as_employer(50)
        self.assertEqual(self.client.get(APPS).data["count"], 1)
        self.assertEqual(self.client.post(f"{APPS}{app_id}/decide/", {"status": "ACCEPTED", "note": "Welcome"}).data["status"], "ACCEPTED")
        self.as_student(1)
        self.assertEqual(self.client.post(f"{APPS}{app_id}/withdraw/").status_code, 409)

    def test_student_sees_only_own_applications(self):
        self.apply(1)
        self.apply(2)
        self.as_student(1)
        self.assertEqual(self.client.get(APPS).data["count"], 1)
        other = JobApplication.objects.get(student_id=2)
        self.assertEqual(self.client.get(f"{APPS}{other.pk}/").status_code, 404)

    def test_cannot_apply_to_contact_only_offer(self):
        offer = self.admin_offer()
        self.as_student()
        self.assertEqual(self.client.post(f"{URL}{offer['id']}/apply/", {"message": "hi"}).status_code, 409)

    def test_purge(self):
        self.apply(1)
        self.as_service()
        res = self.client.delete("/internal/v1/users/50/data/")
        self.assertEqual(res.data["deleted_offers"], 1)
        self.assertEqual(JobApplication.objects.count(), 0)
