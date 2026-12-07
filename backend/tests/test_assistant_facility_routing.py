"""Backend tests for facility-search routing in the authenticated assistant chat."""

import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from dependencies import get_current_user
from models import (
    Conversation,
    ConversationMessage,
    FacilityService,
    HealthcareFacility,
    User,
)
from routes import ai_routes
from security import create_access_token


class AssistantFacilityRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        for model in (User, Conversation, ConversationMessage, HealthcareFacility, FacilityService):
            model.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        for model in (FacilityService, HealthcareFacility, ConversationMessage, Conversation, User):
            model.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(FacilityService).delete()
        self.db.query(HealthcareFacility).delete()
        self.db.query(ConversationMessage).delete()
        self.db.query(Conversation).delete()
        self.db.query(User).delete()

        self.user = User(
            full_name="Chat Test User",
            email="facility-chat@example.test",
            password_hash="unused",
            role="user",
        )
        self.db.add(self.user)
        savar = HealthcareFacility(
            name="Savar Upazila Health Complex",
            name_bangla="\u09b8\u09be\u09ad\u09be\u09b0 \u0989\u09aa\u099c\u09c7\u09b2\u09be \u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af \u0995\u09ae\u09aa\u09cd\u09b2\u09c7\u0995\u09cd\u09b8",
            facility_type="Upazila Health Complex",
            district="Dhaka",
            upazila="Savar",
            area_name="Urban Ward No-06",
            address="Savar Thana Road",
            contact_number="01700000000",
            email="savar@example.test",
            is_searchable=True,
        )
        enam = HealthcareFacility(
            name="Enam Medical Hospital (Pvt.) Ltd.",
            facility_type="Hospital",
            district="Dhaka",
            upazila="Savar",
            area_name="Savar",
            address="Parboti Nagar, Savar",
            contact_number="01800000000",
            email="info@example.test",
            is_searchable=True,
        )
        dhamrai = HealthcareFacility(
            name="Dhamrai Health Center",
            facility_type="Health Center",
            district="Dhaka",
            upazila="Dhamrai",
            area_name="Dhamrai",
            is_searchable=True,
        )
        self.db.add_all([savar, enam, dhamrai])
        self.db.flush()
        self.savar_id = savar.id
        self.enam_id = enam.id
        self.db.add_all([
            FacilityService(
                facility_id=savar.id,
                service_name="Pathology",
                service_category="facility_function",
            ),
            FacilityService(
                facility_id=savar.id,
                service_name="OPD",
                service_category="outpatient services",
            ),
            FacilityService(
                facility_id=savar.id,
                service_name="Ambulance",
                service_category="transport",
            ),
            FacilityService(
                facility_id=enam.id,
                service_name="Cardiology",
                service_category="clinical_department",
            ),
            FacilityService(
                facility_id=enam.id,
                service_name="Pharmacy",
                service_category="pharmacy services",
            ),
            FacilityService(
                facility_id=enam.id,
                service_name="Emergency",
                service_category="urgent care",
            ),
        ])
        self.db.commit()

        app = FastAPI()
        app.include_router(ai_routes.router)

        def override_get_db():
            db = self.SessionFactory()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[get_db] = override_get_db
        app.dependency_overrides[get_current_user] = lambda: self.user
        self.client = TestClient(app)
        self.token = create_access_token({"sub": str(self.user.id)})

    def tearDown(self):
        self.client.close()
        self.db.close()

    def post_chat(self, question, conversation_id=None):
        payload = {"question": question}
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        return self.client.post(
            "/api/assistant/chat",
            json=payload,
            headers={"Authorization": f"Bearer {self.token}"},
        )

    def test_general_health_question_still_uses_rag(self):
        with patch.object(
            ai_routes,
            "generate_healthcare_response",
            return_value="Verified dengue symptom guidance.",
        ) as generate:
            response = self.post_chat("What are dengue symptoms?")

        self.assertEqual(200, response.status_code)
        self.assertEqual("Verified dengue symptom guidance.", response.json()["answer"])
        self.assertEqual([], response.json()["facilities"])
        generate.assert_called_once_with("What are dengue symptoms?")

    def test_bangla_location_only_search_uses_database(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("\u09b8\u09be\u09ad\u09be\u09b0\u09c7 \u0995\u09c0 \u0995\u09c0 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2 \u0986\u099b\u09c7?")

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual([self.enam_id, self.savar_id], [item["id"] for item in body["facilities"]])
        self.assertIn("Savar Upazila Health Complex", body["answer"])
        self.assertIn("Parboti Nagar, Savar", body["answer"])
        generate.assert_not_called()

    def test_bangla_service_only_search_uses_known_english_service_name(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("\u0995\u09cb\u09a5\u09be\u09df Cardiology \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u09aa\u09be\u0993\u09df\u09be \u09af\u09be\u09ac\u09c7?")

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual([self.enam_id], [item["id"] for item in body["facilities"]])
        self.assertEqual(
            [{"service_name": "Cardiology", "service_category": "clinical_department"}],
            body["facilities"][0]["matched_services"],
        )
        generate.assert_not_called()

    def test_conversational_bangla_service_aliases_use_only_matching_records(self):
        cases = (
            ("\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a4\u09c7 \u099a\u09be\u0987", "OPD", self.savar_id),
            ("\u09ac\u09b9\u09bf\u09b0\u09cd\u09ac\u09bf\u09ad\u09be\u0997", "OPD", self.savar_id),
            ("\u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a8\u09cb", "OPD", self.savar_id),
            ("\u09b8\u09be\u09a7\u09be\u09b0\u09a3 \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "OPD", self.savar_id),
            ("\u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "Pharmacy", self.enam_id),
            ("\u0993\u09b7\u09c1\u09a7 \u0995\u09c7\u09a8\u09be\u09b0 \u099c\u09be\u09df\u0997\u09be", "Pharmacy", self.enam_id),
            ("\u09b0\u0995\u09cd\u09a4 \u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u0995\u09b0\u09be\u09ac", "Pathology", self.savar_id),
            ("\u09aa\u09b0\u09c0\u0995\u09cd\u09b7\u09be-\u09a8\u09bf\u09b0\u09c0\u0995\u09cd\u09b7\u09be \u0995\u09cb\u09a5\u09be\u09df \u09b9\u09df", "Pathology", self.savar_id),
            ("\u09aa\u09cd\u09af\u09be\u09a5\u09b2\u099c\u09bf", "Pathology", self.savar_id),
            ("\u0985\u09cd\u09af\u09be\u09ae\u09cd\u09ac\u09c1\u09b2\u09c7\u09a8\u09cd\u09b8 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "Ambulance", self.savar_id),
            ("\u09b0\u09cb\u0997\u09c0 \u09a8\u09c7\u0993\u09df\u09be\u09b0 \u0997\u09be\u09dc\u09bf", "Ambulance", self.savar_id),
            ("\u099c\u09b0\u09c1\u09b0\u09bf \u099a\u09bf\u0995\u09bf\u09ce\u09b8\u09be \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac", "Emergency", self.enam_id),
            ("\u099c\u09b0\u09c1\u09b0\u09bf \u09ac\u09bf\u09ad\u09be\u0997", "Emergency", self.enam_id),
        )

        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            for phrase, service_name, facility_id in cases:
                with self.subTest(phrase=phrase):
                    response = self.post_chat(phrase)
                    self.assertEqual(200, response.status_code)
                    facilities = response.json()["facilities"]
                    self.assertEqual([facility_id], [item["id"] for item in facilities])
                    self.assertEqual(
                        [service_name],
                        [item["service_name"] for item in facilities[0]["matched_services"]],
                    )
        generate.assert_not_called()

    def test_bangla_service_alias_with_no_matching_location_returns_no_facility(self):
        response = self.post_chat(
            "Dhamrai-এ \u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac?"
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])
        self.assertIn("\u09b8\u09cd\u09ac\u09be\u09b8\u09cd\u09a5\u09cd\u09af\u0995\u09c7\u09a8\u09cd\u09a6\u09cd\u09b0", response.json()["answer"])

    def test_bangla_service_alias_without_database_service_returns_no_facility(self):
        self.db.query(FacilityService).filter(
            FacilityService.service_name == "Pharmacy"
        ).delete(synchronize_session=False)
        self.db.commit()

        response = self.post_chat(
            "\u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac?"
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])

    def test_bangla_location_and_service_alias_apply_both_filters(self):
        response = self.post_chat(
            "\u09b8\u09be\u09ad\u09be\u09b0\u09c7 \u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac?"
        )

        self.assertEqual(200, response.status_code)
        facilities = response.json()["facilities"]
        self.assertEqual([self.enam_id], [item["id"] for item in facilities])
        self.assertEqual(
            ["Pharmacy"],
            [item["service_name"] for item in facilities[0]["matched_services"]],
        )

    def test_ambiguous_bangla_service_request_asks_which_service(self):
        response = self.post_chat(
            "\u09a1\u09be\u0995\u09cd\u09a4\u09be\u09b0 \u09a6\u09c7\u0996\u09be\u09a4\u09c7 \u099a\u09be\u0987 \u0993 \u0993\u09b7\u09c1\u09a7 \u0995\u09cb\u09a5\u09be\u09df \u09aa\u09be\u09ac?"
        )

        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])
        self.assertIn("\u0995\u09cb\u09a8 \u09b8\u09c7\u09ac\u09be\u099f\u09bf", response.json()["answer"])

    def test_english_service_only_search_uses_database_records(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("Where can I find Cardiology?")

        self.assertEqual(200, response.status_code)
        self.assertEqual([self.enam_id], [item["id"] for item in response.json()["facilities"]])
        generate.assert_not_called()

    def test_english_location_and_service_search_applies_both_filters(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("Which hospital in Savar has Cardiology?")

        self.assertEqual(200, response.status_code)
        self.assertEqual([self.enam_id], [item["id"] for item in response.json()["facilities"]])
        generate.assert_not_called()

    def test_english_location_only_query(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("What hospitals are in Savar?")
        self.assertEqual(200, response.status_code)
        self.assertEqual(2, len(response.json()["facilities"]))
        generate.assert_not_called()

    def test_missing_location_asks_user_to_choose_area(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("What hospitals are available?")

        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])
        self.assertIn("\u0995\u09cb\u09a8 \u098f\u09b2\u09be\u0995\u09be", response.json()["answer"])
        generate.assert_not_called()

    def test_unverified_or_missing_service_returns_no_database_matches(self):
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            response = self.post_chat("Where can I get Pediatrics care?")

        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])
        self.assertIn("\u09af\u09be\u099a\u09be\u0987\u0995\u09c3\u09a4", response.json()["answer"])
        generate.assert_not_called()

    def test_no_matching_known_service_returns_clear_no_result(self):
        response = self.post_chat("Which hospital in Dhamrai has Cardiology?")
        self.assertEqual(200, response.status_code)
        self.assertEqual([], response.json()["facilities"])
        self.assertIn("\u09aa\u09be\u0993\u09af\u09bc\u09be \u09af\u09be\u09af\u09bc\u09a8\u09bf", response.json()["answer"])

    def test_facility_results_are_saved_readably_in_conversation_history(self):
        response = self.post_chat("What hospital in Savar has Cardiology?")
        self.assertEqual(200, response.status_code)
        conversation_id = response.json()["conversation_id"]
        saved = (
            self.db.query(ConversationMessage)
            .filter_by(conversation_id=conversation_id, role="assistant")
            .one()
        )
        self.assertIn("Enam Medical Hospital", saved.content)
        self.assertIn("Parboti Nagar, Savar", saved.content)
        self.assertIn("Cardiology", saved.content)
        self.assertIn("clinical_department", saved.content)
        self.assertEqual(response.json()["answer"], saved.content)

    def test_mixed_question_sends_only_general_clause_to_gemini(self):
        with patch.object(
            ai_routes,
            "generate_healthcare_response",
            return_value="RAG symptom response.",
        ) as generate:
            response = self.post_chat(
                "What are dengue symptoms and where is Cardiology available in Savar?"
            )

        self.assertEqual(200, response.status_code)
        generate.assert_called_once_with("What are dengue symptoms")
        self.assertIn("RAG symptom response.", response.json()["answer"])
        self.assertEqual([self.enam_id], [item["id"] for item in response.json()["facilities"]])

    def test_multi_turn_facility_query_with_location_followup(self):
        """Test that a facility query needing location works with a location follow-up."""
        # First turn: ask about Enam Medical Hospital departments (needs location)
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            first_response = self.post_chat(
                "এনাম মেডিকেল হাসপাতালে কী কী বিভাগ আছে?"
            )

        self.assertEqual(200, first_response.status_code)
        first_body = first_response.json()
        self.assertEqual([], first_body["facilities"])
        self.assertIn("কোন এলাকা বা উপজেলার হাসপাতাল/স্বাস্থ্যকেন্দ্র খুঁজছেন", first_body["answer"])
        self.assertIn("এলাকার নাম বলুন", first_body["answer"])
        conversation_id = first_body["conversation_id"]
        generate.assert_not_called()

        # Second turn: provide location "savar"
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            second_response = self.post_chat(
                "savar",
                conversation_id=conversation_id,
            )

        self.assertEqual(200, second_response.status_code)
        second_body = second_response.json()
        self.assertEqual([self.enam_id], [item["id"] for item in second_body["facilities"]])
        self.assertIn("Enam Medical Hospital", second_body["answer"])
        self.assertIn("Cardiology", second_body["answer"])
        self.assertIn("Emergency", second_body["answer"])
        self.assertIn("Pharmacy", second_body["answer"])
        generate.assert_not_called()

    def test_multi_turn_facility_query_with_location_followup_bangla(self):
        """Test that a facility query needing location works with a Bangla location follow-up."""
        # First turn: ask about Enam Medical Hospital departments (needs location)
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            first_response = self.post_chat(
                "এনাম মেডিকেল হাসপাতালে কী কী বিভাগ আছে?"
            )

        self.assertEqual(200, first_response.status_code)
        conversation_id = first_response.json()["conversation_id"]
        generate.assert_not_called()

        # Second turn: provide location in Bangla "সাভার"
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            second_response = self.post_chat(
                "সাভার",
                conversation_id=conversation_id,
            )

        self.assertEqual(200, second_response.status_code)
        second_body = second_response.json()
        self.assertEqual([self.enam_id], [item["id"] for item in second_body["facilities"]])
        self.assertIn("Enam Medical Hospital", second_body["answer"])
        self.assertIn("Cardiology", second_body["answer"])
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()

