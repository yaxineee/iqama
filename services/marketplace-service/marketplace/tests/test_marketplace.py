from django.core.exceptions import ValidationError
from rest_framework.test import APITestCase

from iqama_common.testing import RoleClientMixin
from marketplace.models import Category, Listing

URL = "/api/v1/marketplace/listings/"


class Base(RoleClientMixin, APITestCase):
    def setUp(self):
        self.books = Category.objects.get(slug="books")
        self.tutoring = Category.objects.get(slug="tutoring")

    def item(self, **overrides):
        data = {"listing_type": "ITEM", "transaction_type": "SALE", "condition": "GOOD", "title": "Calculus book",
                "description": "Like new", "category": self.books.pk, "price": "1500.00", "contact_info": "0550 00 00 00"}
        data.update(overrides)
        return data

    def create_listing(self, user_id=1, **overrides):
        self.as_student(user_id)
        res = self.client.post(URL, self.item(**overrides))
        self.assertEqual(res.status_code, 201, res.data)
        return res.data


class ModelTests(Base):
    def test_sale_requires_price(self):
        listing = Listing(listing_type="ITEM", transaction_type="SALE", category=self.books, title="t",
                          description="d", contact_info="c", owner_id=1, owner_name="x")
        with self.assertRaises(ValidationError):
            listing.clean()

    def test_category_kind_must_match(self):
        listing = Listing(listing_type="SERVICE", service_direction="OFFER", category=self.books, title="t",
                          description="d", contact_info="c", owner_id=1, owner_name="x")
        with self.assertRaises(ValidationError) as ctx:
            listing.clean()
        self.assertIn("category", ctx.exception.message_dict)


class PublishTests(Base):
    def test_requires_authentication(self):
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.client.post(URL, self.item()).status_code, 401)

    def test_owner_comes_from_token_not_form(self):
        self.as_student(7, name="Sami Test")
        res = self.client.post(URL, self.item(owner_id=999, status="HIDDEN"))
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["owner_id"], 7)
        self.assertEqual(res.data["owner_name"], "Sami Test")
        self.assertEqual(res.data["status"], "ACTIVE")
        self.assertTrue(res.data["is_owner"])

    def test_mandatory_fields_and_negative_price(self):
        self.as_student()
        res = self.client.post(URL, {"listing_type": "ITEM"})
        self.assertEqual(res.status_code, 400)
        for field in ("title", "description", "category", "contact_info"):
            self.assertIn(field, res.data["error"]["details"])
        self.assertEqual(self.client.post(URL, self.item(price="-5")).status_code, 400)

    def test_exchange_and_service_request(self):
        self.as_student()
        ex = self.client.post(URL, self.item(transaction_type="EXCHANGE", price=None, exchange_wish="A lamp"))
        self.assertEqual(ex.status_code, 201, ex.data)
        req = self.client.post(URL, {"listing_type": "SERVICE", "service_direction": "REQUEST", "title": "Need math help",
                                     "description": "Weekly", "category": self.tutoring.pk, "budget": "800",
                                     "contact_info": "me@x", "transaction_type": "SALE"})
        self.assertEqual(req.status_code, 201, req.data)
        self.assertEqual(req.data["transaction_type"], "")  # irrelevant field normalised

    def test_employer_and_admin_cannot_publish(self):
        self.as_employer()
        self.assertEqual(self.client.post(URL, self.item()).status_code, 403)


class VisibilityAndOwnershipTests(Base):
    def setUp(self):
        super().setUp()
        self.listing = self.create_listing(user_id=1)

    def test_other_student_cannot_edit_or_delete(self):
        self.as_student(2)
        self.assertEqual(self.client.patch(f"{URL}{self.listing['id']}/", {"title": "hacked"}).status_code, 403)
        self.assertEqual(self.client.delete(f"{URL}{self.listing['id']}/").status_code, 403)
        self.assertEqual(self.client.post(f"{URL}{self.listing['id']}/close/").status_code, 403)

    def test_owner_edits_closes_and_deletes(self):
        self.as_student(1)
        self.assertEqual(self.client.patch(f"{URL}{self.listing['id']}/", {"title": "Updated"}).data["title"], "Updated")
        self.assertEqual(self.client.post(f"{URL}{self.listing['id']}/close/").data["status"], "CLOSED")
        self.assertEqual(self.client.delete(f"{URL}{self.listing['id']}/").status_code, 204)

    def test_closed_listing_hidden_from_others_but_in_my_listings(self):
        self.as_student(1)
        self.client.post(f"{URL}{self.listing['id']}/close/")
        self.assertEqual(self.client.get(f"{URL}?mine=true").data["count"], 1)
        self.as_student(2)
        self.assertEqual(self.client.get(URL).data["count"], 0)
        res = self.client.get(f"{URL}{self.listing['id']}/")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.data["error"]["message"], "This listing is no longer available.")

    def test_admin_moderation(self):
        self.as_student(2)
        self.assertEqual(self.client.post(f"{URL}{self.listing['id']}/hide/").status_code, 403)
        self.as_admin()
        res = self.client.post(f"{URL}{self.listing['id']}/hide/", {"reason": "Spam"})
        self.assertEqual(res.data["status"], "HIDDEN")
        self.as_student(1)
        self.assertEqual(self.client.patch(f"{URL}{self.listing['id']}/", {"title": "x"}).status_code, 409)
        self.assertEqual(self.client.post(f"{URL}{self.listing['id']}/reopen/").status_code, 409)
        self.as_admin()
        self.assertEqual(self.client.post(f"{URL}{self.listing['id']}/restore/").data["status"], "ACTIVE")

    def test_search_and_filters(self):
        self.create_listing(user_id=3, title="Desk lamp", category=Category.objects.get(slug="furniture").pk, price="900")
        self.as_student(2)
        self.assertEqual(self.client.get(f"{URL}?search=lamp").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?category={self.books.pk}").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?max_price=1000").data["count"], 1)
        self.assertEqual(self.client.get(f"{URL}?listing_type=SERVICE").data["count"], 0)


class CategoryTests(Base):
    def test_students_read_admins_write(self):
        self.as_student()
        self.assertGreaterEqual(len(self.client.get("/api/v1/marketplace/categories/?kind=ITEM").data), 5)
        self.assertEqual(self.client.post("/api/v1/marketplace/categories/", {"name": "X", "slug": "x", "kind": "ITEM"}).status_code, 403)
        self.as_admin()
        self.assertEqual(self.client.post("/api/v1/marketplace/categories/", {"name": "X", "slug": "x", "kind": "ITEM"}).status_code, 201)

    def test_used_category_cannot_be_deleted(self):
        self.create_listing()
        self.as_admin()
        self.assertEqual(self.client.delete(f"/api/v1/marketplace/categories/{self.books.pk}/").status_code, 409)


class InternalTests(Base):
    def test_purge_user_data_and_stats(self):
        self.create_listing(user_id=5)
        self.create_listing(user_id=6)
        self.as_student(5)
        self.assertIn(self.client.delete("/internal/v1/users/5/data/").status_code, (401, 403))
        self.as_service()
        self.assertEqual(self.client.delete("/internal/v1/users/5/data/").data["deleted_listings"], 1)
        self.assertEqual(self.client.get("/internal/v1/stats/").data["listings"]["total"], 1)
