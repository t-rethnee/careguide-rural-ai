"""Tests for Admin-only facility contact updates."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from models import HealthcareFacility, User
from routes import admin_facility_routes
from security import create_access_token


class AdminFacilityManagementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        User.__table__.create(cls.engine)
        HealthcareFacility.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        HealthcareFacility.__table__.drop(cls.engine)
        User.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(HealthcareFacility).delete()
        self.db.query(User).delete()
        self.user = User(
            full_name="Facility User",
            email="facility-user@example.test",
            password_hash="unused",
            role="user",
        )
        self.admin = User(
            full_name="Facility Admin",
            email="facility-admin@example.test",
            password_hash="unused",
            role="admin",
        )
        self.facility = HealthcareFacility(
            name="Rural Health Center",
            facility_type="Health Center",
            district="Dhaka",
            upazila="Savar",
            area_name="Test Area",
            address="Old road",
            contact_number="01700000000",
            email="old@example.com",
            is_verified=False,
        )
        self.db.add_all([self.user, self.admin, self.facility])
        self.db.commit()
        self.user_token = create_access_token({"sub": str(self.user.id)})
        self.admin_token = create_access_token({"sub": str(self.admin.id)})

        app = FastAPI()
        app.include_router(admin_facility_routes.router)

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

    def test_admin_updates_contact_fields_and_normalizes_values(self):
        response = self.client.patch(
            f"/api/admin/facilities/{self.facility.id}",
            json={
                "address": "  New clinic road  ",
                "contact_number": "  +880 1700 000 000  ",
                "email": "  CONTACT@example.com  ",
            },
            headers=self.headers(self.admin_token),
        )

        self.assertEqual(200, response.status_code, response.text)
        self.assertEqual("New clinic road", response.json()["address"])
        self.assertEqual("+880 1700 000 000", response.json()["contact_number"])
        self.assertEqual("CONTACT@example.com", response.json()["email"])
        self.assertEqual("Rural Health Center", response.json()["name"])
        self.assertFalse(self.db.get(HealthcareFacility, self.facility.id).is_verified)

    def test_general_users_cannot_list_or_update_facilities(self):
        listing = self.client.get(
            "/api/admin/facilities/", headers=self.headers(self.user_token)
        )
        update = self.client.patch(
            f"/api/admin/facilities/{self.facility.id}",
            json={"address": "Changed by user"},
            headers=self.headers(self.user_token),
        )

        self.assertEqual(403, listing.status_code)
        self.assertEqual(403, update.status_code)
        self.assertEqual("Old road", self.db.get(
            HealthcareFacility, self.facility.id
        ).address)

    def test_admin_can_search_facility_list(self):
        response = self.client.get(
            "/api/admin/facilities/",
            params={"search": "Rural Health", "offset": 0, "limit": 10},
            headers=self.headers(self.admin_token),
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual(1, response.json()["total"])
        self.assertEqual("Rural Health Center", response.json()["facilities"][0]["name"])

    def test_invalid_facility_id_returns_not_found(self):
        response = self.client.patch(
            "/api/admin/facilities/987654",
            json={"address": "New road"},
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(404, response.status_code)

    def test_invalid_input_is_rejected(self):
        invalid_email = self.client.patch(
            f"/api/admin/facilities/{self.facility.id}",
            json={"email": "not-an-email"},
            headers=self.headers(self.admin_token),
        )
        invalid_phone = self.client.patch(
            f"/api/admin/facilities/{self.facility.id}",
            json={"contact_number": "call me maybe"},
            headers=self.headers(self.admin_token),
        )
        empty_update = self.client.patch(
            f"/api/admin/facilities/{self.facility.id}",
            json={},
            headers=self.headers(self.admin_token),
        )

        self.assertEqual(422, invalid_email.status_code)
        self.assertEqual(422, invalid_phone.status_code)
        self.assertEqual(422, empty_update.status_code)


if __name__ == "__main__":
    unittest.main()
