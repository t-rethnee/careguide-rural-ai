"""API tests for facility search service details."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from models import FacilityService, HealthcareFacility
from routes.facility_routes import router


class FacilityServiceSearchAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        HealthcareFacility.__table__.create(cls.engine)
        FacilityService.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        FacilityService.__table__.drop(cls.engine)
        HealthcareFacility.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(FacilityService).delete()
        self.db.query(HealthcareFacility).delete()
        savar = HealthcareFacility(
            name="Savar Community Hospital",
            facility_type="Hospital",
            district="Dhaka",
            upazila="Savar",
            area_name="Savar Bazar",
            is_searchable=True,
        )
        other = HealthcareFacility(
            name="Dhamrai Health Center",
            facility_type="Health Center",
            district="Dhaka",
            upazila="Dhamrai",
            area_name="Dhamrai",
            is_searchable=True,
        )
        self.db.add_all([savar, other])
        self.db.flush()
        self.savar_id = savar.id
        self.other_id = other.id
        self.db.add_all(
            [
                FacilityService(
                    facility_id=savar.id,
                    service_name="Pathology",
                    service_category="diagnostics",
                ),
                FacilityService(
                    facility_id=savar.id,
                    service_name="X-ray",
                    service_category="diagnostics",
                ),
                FacilityService(
                    facility_id=other.id,
                    service_name="Emergency",
                    service_category="urgent care",
                ),
            ]
        )
        self.db.commit()

        app = FastAPI()
        app.include_router(router)

        def override_get_db():
            db = self.SessionFactory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(app)

    def tearDown(self):
        self.client.close()
        self.db.close()

    def test_service_name_search_returns_matching_service(self):
        response = self.client.get(
            "/api/facilities/search", params={"service": "pathology"}
        )
        self.assertEqual(200, response.status_code)
        results = response.json()
        self.assertEqual(1, len(results))
        self.assertEqual(self.savar_id, results[0]["id"])
        self.assertEqual(
            [{"service_name": "Pathology", "service_category": "diagnostics"}],
            results[0]["matched_services"],
        )

    def test_service_category_search_returns_all_matching_services(self):
        response = self.client.get(
            "/api/facilities/search", params={"service": "diagnostics"}
        )
        self.assertEqual(200, response.status_code)
        results = response.json()
        self.assertEqual(1, len(results))
        self.assertEqual(
            ["Pathology", "X-ray"],
            [item["service_name"] for item in results[0]["matched_services"]],
        )

    def test_multiple_matching_services_do_not_duplicate_facility(self):
        response = self.client.get(
            "/api/facilities/search", params={"service": "diagn"}
        )
        self.assertEqual(200, response.status_code)
        results = response.json()
        self.assertEqual(1, len(results))
        self.assertEqual(2, len(results[0]["matched_services"]))

    def test_no_matching_services_returns_empty_results(self):
        response = self.client.get(
            "/api/facilities/search", params={"service": "not-listed"}
        )
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json())

    def test_location_search_preserves_facilities_and_includes_services(self):
        response = self.client.get(
            "/api/facilities/search", params={"location": "Savar"}
        )
        self.assertEqual(200, response.status_code)
        results = response.json()
        self.assertEqual([self.savar_id], [item["id"] for item in results])
        self.assertEqual(
            ["Pathology", "X-ray"],
            [item["service_name"] for item in results[0]["matched_services"]],
        )
        self.assertEqual("Savar Community Hospital", results[0]["name"])


if __name__ == "__main__":
    unittest.main()
