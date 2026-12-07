"""Tests for Admin emergency-contact management and verified public retrieval."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from models import EmergencyContact, HealthcareFacility, User
from routes import admin_emergency_contact_routes, emergency_contact_routes
from security import create_access_token


class EmergencyContactRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        for model in (User, HealthcareFacility, EmergencyContact):
            model.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        for model in (EmergencyContact, HealthcareFacility, User):
            model.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(EmergencyContact).delete()
        self.db.query(HealthcareFacility).delete()
        self.db.query(User).delete()
        self.admin = User(
            full_name="Emergency Admin",
            email="emergency-admin@example.test",
            password_hash="unused",
            role="admin",
        )
        self.user = User(
            full_name="Emergency User",
            email="emergency-user@example.test",
            password_hash="unused",
            role="user",
        )
        self.facility = HealthcareFacility(
            name="Rural Health Center",
            name_bangla="গ্রামীণ স্বাস্থ্যকেন্দ্র",
            facility_type="Health Center",
            district="Dhaka",
            upazila="Savar",
            area_name="Test Area",
        )
        self.db.add_all([self.admin, self.user, self.facility])
        self.db.commit()
        self.admin_token = create_access_token({"sub": str(self.admin.id)})
        self.user_token = create_access_token({"sub": str(self.user.id)})

        app = FastAPI()
        app.include_router(emergency_contact_routes.router)
        app.include_router(admin_emergency_contact_routes.router)

        def override_get_db():
            session = self.SessionFactory()
            try:
                yield session
            finally:
                session.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.db.close()

    @staticmethod
    def headers(token):
        return {"Authorization": f"Bearer {token}"}

    def payload(self, **values):
        return {
            "facility_id": self.facility.id,
            "contact_number": "+880 1700 000 000",
            "contact_type": "জরুরি বিভাগ",
            "source_name": "Hospital office",
            **values,
        }

    def create_contact(self, **values):
        return self.client.post(
            "/api/admin/emergency-contacts/",
            json=self.payload(**values),
            headers=self.headers(self.admin_token),
        )

    def test_new_contacts_remain_unverified_until_explicit_action(self):
        response = self.create_contact()
        self.assertEqual(201, response.status_code, response.text)
        self.assertFalse(response.json()["is_verified"])
        self.assertIsNone(response.json()["verification_date"])

        public = self.client.get("/api/emergency-contacts/")
        self.assertEqual(200, public.status_code)
        self.assertEqual([], public.json())

        verified = self.client.patch(
            f"/api/admin/emergency-contacts/{response.json()['id']}/verification",
            json={"is_verified": True},
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(200, verified.status_code, verified.text)
        self.assertTrue(verified.json()["is_verified"])
        self.assertIsNotNone(verified.json()["verification_date"])

    def test_only_admin_can_create_edit_or_verify(self):
        contact_id = self.create_contact().json()["id"]
        create = self.client.post(
            "/api/admin/emergency-contacts/",
            json=self.payload(),
            headers=self.headers(self.user_token),
        )
        edit = self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}",
            json={"contact_number": "01711111111"},
            headers=self.headers(self.user_token),
        )
        verify = self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}/verification",
            json={"is_verified": True},
            headers=self.headers(self.user_token),
        )
        listing = self.client.get(
            "/api/admin/emergency-contacts/",
            headers=self.headers(self.user_token),
        )
        self.assertEqual(403, create.status_code)
        self.assertEqual(403, edit.status_code)
        self.assertEqual(403, verify.status_code)
        self.assertEqual(403, listing.status_code)

    def test_public_retrieval_excludes_unverified_contacts_and_includes_facility(self):
        self.create_contact(contact_number="01700000001")
        verified_response = self.create_contact(contact_number="01700000002")
        self.assertEqual(201, verified_response.status_code)
        contact_id = verified_response.json()["id"]
        self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}/verification",
            json={"is_verified": True},
            headers=self.headers(self.admin_token),
        )

        public = self.client.get("/api/emergency-contacts/")
        self.assertEqual(200, public.status_code)
        self.assertEqual(1, len(public.json()))
        returned = public.json()[0]
        self.assertEqual("01700000002", returned["contact_number"])
        self.assertTrue(returned["is_verified"])
        self.assertEqual(self.facility.id, returned["facility"]["id"])
        self.assertEqual("গ্রামীণ স্বাস্থ্যকেন্দ্র", returned["facility"]["name_bangla"])

    def test_no_verified_contacts_returns_empty_list(self):
        self.create_contact()
        response = self.client.get("/api/emergency-contacts/")
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json())

    def test_invalid_contact_information_is_rejected(self):
        response = self.create_contact(contact_number="not a phone")
        self.assertEqual(422, response.status_code)

    def test_admin_can_unverify_and_contact_edits_require_reverification(self):
        contact_id = self.create_contact().json()["id"]
        verified = self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}/verification",
            json={"is_verified": True},
            headers=self.headers(self.admin_token),
        )
        self.assertTrue(verified.json()["is_verified"])

        edited = self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}",
            json={"contact_number": "01711111111"},
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(200, edited.status_code)
        self.assertFalse(edited.json()["is_verified"])
        self.assertIsNone(edited.json()["verification_date"])

        public = self.client.get("/api/emergency-contacts/")
        self.assertEqual([], public.json())

        unverified = self.client.patch(
            f"/api/admin/emergency-contacts/{contact_id}/verification",
            json={"is_verified": False},
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(200, unverified.status_code)
        self.assertFalse(unverified.json()["is_verified"])


if __name__ == "__main__":
    unittest.main()
