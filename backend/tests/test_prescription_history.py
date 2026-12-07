"""Tests for consent-based, user-scoped prescription explanation history."""

import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from models import PrescriptionExplanationHistory, User
from routes import prescription_routes
from schemas import BanglaPrescriptionExplanation, PrescriptionOCRResult
from security import create_access_token


class PrescriptionHistoryAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        User.__table__.create(cls.engine)
        PrescriptionExplanationHistory.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        PrescriptionExplanationHistory.__table__.drop(cls.engine)
        User.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(PrescriptionExplanationHistory).delete()
        self.db.query(User).delete()
        self.user = User(
            full_name="Test User",
            email="prescription-user@example.test",
            password_hash="unused",
            role="user",
        )
        self.other_user = User(
            full_name="Other User",
            email="prescription-other@example.test",
            password_hash="unused",
            role="user",
        )
        self.db.add_all([self.user, self.other_user])
        self.db.commit()
        self.user_token = create_access_token({"sub": str(self.user.id)})
        self.other_token = create_access_token({"sub": str(self.other_user.id)})

        app = FastAPI()
        app.include_router(prescription_routes.router)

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

    def headers(self, token=None):
        token = token or self.user_token
        return {"Authorization": f"Bearer {token}"}

    def explanation_payload(self, **extra):
        return {
            "medicines": [
                {
                    "medicine_name": "Example medicine",
                    "strength": "10 mg",
                    "instructions": "as written",
                    "duration": "3 days",
                    "uncertain_fields": [],
                }
            ],
            "other_instructions": ["with food"],
            "confirmed": True,
            **extra,
        }

    def explain(self, token=None, **extra):
        return self.client.post(
            "/api/prescriptions/explain",
            json=self.explanation_payload(**extra),
            headers=self.headers(token),
        )

    def test_missing_or_false_consent_never_saves_history(self):
        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=BanglaPrescriptionExplanation(
                explanation_bangla="Bangla explanation",
                medicine_explanations=["Medicine explanation"],
            ),
        ):
            missing_consent = self.explain()
            false_consent = self.explain(consent_to_save=False)

        self.assertEqual(200, missing_consent.status_code)
        self.assertEqual(200, false_consent.status_code)
        self.assertEqual(0, self.db.query(PrescriptionExplanationHistory).count())

    def test_true_consent_saves_only_confirmed_details_and_explanation(self):
        explanation = BanglaPrescriptionExplanation(
            explanation_bangla="Bangla explanation",
            medicine_explanations=["Medicine explanation"],
        )
        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=explanation,
        ):
            response = self.explain(consent_to_save=True, user_id=self.other_user.id)

        self.assertEqual(200, response.status_code)
        saved = self.db.query(PrescriptionExplanationHistory).one()
        self.assertEqual(self.user.id, saved.user_id)
        self.assertEqual("Bangla explanation", saved.explanation_bangla)
        self.assertEqual(["Medicine explanation"], saved.medicine_explanations)
        self.assertEqual(
            {"medicines", "other_instructions", "confirmed"},
            set(saved.confirmed_details),
        )
        self.assertNotIn("consent_to_save", saved.confirmed_details)
        self.assertNotIn("user_id", saved.confirmed_details)

    def test_saved_history_accepts_configured_maximum_field_sizes(self):
        maximum_payload = {
            "medicines": [
                {
                    "medicine_name": "M" * 200,
                    "strength": "S" * 100,
                    "instructions": "I" * 1000,
                    "duration": "D" * 200,
                    "uncertain_fields": ["U" * 64] * 10,
                }
                for _ in range(20)
            ],
            "other_instructions": ["O" * 2000] * 25,
            "confirmed": True,
            "consent_to_save": True,
        }
        maximum_explanation = BanglaPrescriptionExplanation(
            explanation_bangla="B" * 12000,
            medicine_explanations=["E" * 5000] * 20,
        )
        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=maximum_explanation,
        ):
            response = self.client.post(
                "/api/prescriptions/explain",
                json=maximum_payload,
                headers=self.headers(),
            )

        self.assertEqual(200, response.status_code)
        saved = self.db.query(PrescriptionExplanationHistory).one()
        self.assertEqual(200, len(saved.confirmed_details["medicines"][0]["medicine_name"]))
        self.assertEqual(1000, len(saved.confirmed_details["medicines"][0]["instructions"]))
        self.assertEqual(2000, len(saved.confirmed_details["other_instructions"][0]))
        self.assertEqual(12000, len(saved.explanation_bangla))
        self.assertEqual(5000, len(saved.medicine_explanations[0]))

    def test_oversized_user_fields_return_validation_errors_without_saving(self):
        oversized_payloads = []

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["medicine_name"] = "M" * 201
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["strength"] = "S" * 101
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["instructions"] = "I" * 1001
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["duration"] = "D" * 201
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["uncertain_fields"] = ["U" * 65]
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"][0]["uncertain_fields"] = ["field"] * 11
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["other_instructions"] = ["O" * 2001]
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["medicines"] = [{}] * 21
        oversized_payloads.append(payload)

        payload = self.explanation_payload(consent_to_save=True)
        payload["other_instructions"] = ["ok"] * 26
        oversized_payloads.append(payload)

        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=BanglaPrescriptionExplanation(
                explanation_bangla="Bangla explanation",
                medicine_explanations=["Medicine explanation"],
            ),
        ) as generate:
            responses = [
                self.client.post(
                    "/api/prescriptions/explain",
                    json=payload,
                    headers=self.headers(),
                )
                for payload in oversized_payloads
            ]

        for response in responses:
            self.assertEqual(422, response.status_code)
            self.assertTrue(response.json()["detail"])
        generate.assert_not_called()
        self.assertEqual(0, self.db.query(PrescriptionExplanationHistory).count())

    def test_oversized_generated_text_is_rejected_before_database_insert(self):
        oversized_explanations = [
            BanglaPrescriptionExplanation(
                explanation_bangla="B" * 12001,
                medicine_explanations=["Medicine explanation"],
            ),
            BanglaPrescriptionExplanation(
                explanation_bangla="Bangla explanation",
                medicine_explanations=["E" * 5001],
            ),
        ]
        for oversized_explanation in oversized_explanations:
            with patch.object(
                prescription_routes,
                "generate_bangla_prescription_explanation",
                return_value=oversized_explanation,
            ):
                response = self.explain(consent_to_save=True)

            self.assertEqual(502, response.status_code)
            self.assertEqual("HISTORY_CONTENT_TOO_LARGE", response.json()["detail"]["code"])
            self.assertIn("nothing was saved", response.json()["detail"]["message"])
        self.assertEqual(0, self.db.query(PrescriptionExplanationHistory).count())

    def test_upload_image_and_raw_ocr_text_are_not_persisted(self):
        ocr = PrescriptionOCRResult(
            prescription_text="Raw OCR transcription",
            medicines=[],
            verified=False,
        )
        with patch.object(prescription_routes, "validate_prescription_image"), patch.object(
            prescription_routes,
            "extract_prescription_ocr",
            return_value=ocr,
        ):
            upload = self.client.post(
                "/api/prescriptions/upload",
                files={"file": ("mock.png", b"mock-image-bytes", "image/png")},
                headers=self.headers(),
            )
        self.assertEqual(200, upload.status_code)
        self.assertEqual("Raw OCR transcription", upload.json()["prescription_text"])

        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=BanglaPrescriptionExplanation(
                explanation_bangla="Bangla explanation",
                medicine_explanations=["Medicine explanation"],
            ),
        ):
            saved_response = self.explain(consent_to_save=True)
        self.assertEqual(200, saved_response.status_code)

        saved = self.db.query(PrescriptionExplanationHistory).one()
        column_names = {column.name for column in PrescriptionExplanationHistory.__table__.columns}
        self.assertEqual(
            {
                "id",
                "user_id",
                "confirmed_details",
                "explanation_bangla",
                "medicine_explanations",
                "created_at",
                "updated_at",
            },
            column_names,
        )
        self.assertNotIn("Raw OCR transcription", str(saved.confirmed_details))
        self.assertNotIn("mock-image-bytes", str(saved.confirmed_details))

    def test_history_list_retrieval_and_deletion_are_owner_scoped(self):
        explanation = BanglaPrescriptionExplanation(
            explanation_bangla="Bangla explanation",
            medicine_explanations=["Medicine explanation"],
        )
        with patch.object(
            prescription_routes,
            "generate_bangla_prescription_explanation",
            return_value=explanation,
        ):
            own = self.explain(consent_to_save=True)
            other = self.explain(self.other_token, consent_to_save=True)

        own_id = self.db.query(PrescriptionExplanationHistory).filter_by(
            user_id=self.user.id
        ).one().id
        other_id = self.db.query(PrescriptionExplanationHistory).filter_by(
            user_id=self.other_user.id
        ).one().id
        self.assertEqual(200, own.status_code)
        self.assertEqual(200, other.status_code)

        listing = self.client.get("/api/prescriptions/history?offset=0&limit=10", headers=self.headers())
        self.assertEqual(200, listing.status_code)
        self.assertEqual(1, listing.json()["total"])
        self.assertEqual([own_id], [entry["id"] for entry in listing.json()["items"]])

        detail = self.client.get(f"/api/prescriptions/history/{own_id}", headers=self.headers())
        self.assertEqual(200, detail.status_code)
        self.assertEqual("Bangla explanation", detail.json()["explanation_bangla"])
        self.assertEqual("Example medicine", detail.json()["confirmed_details"]["medicines"][0]["medicine_name"])

        other_detail = self.client.get(f"/api/prescriptions/history/{other_id}", headers=self.headers())
        other_delete = self.client.delete(f"/api/prescriptions/history/{other_id}", headers=self.headers())
        self.assertEqual(404, other_detail.status_code)
        self.assertEqual(404, other_delete.status_code)
        self.assertIsNotNone(self.db.get(PrescriptionExplanationHistory, other_id))

        deleted = self.client.delete(f"/api/prescriptions/history/{own_id}", headers=self.headers())
        self.assertEqual(200, deleted.status_code)
        self.assertIsNone(self.db.get(PrescriptionExplanationHistory, own_id))

    def test_history_endpoints_require_authentication(self):
        self.assertIn(self.client.get("/api/prescriptions/history").status_code, (401, 403))
        self.assertIn(self.client.get("/api/prescriptions/history/1").status_code, (401, 403))
        self.assertIn(self.client.delete("/api/prescriptions/history/1").status_code, (401, 403))


if __name__ == "__main__":
    unittest.main()
