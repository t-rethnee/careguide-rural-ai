"""Backend tests for FR-36 report submission, ownership, and admin review."""

import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from database import get_db
from models import (
    Conversation,
    ConversationMessage,
    HealthcareFacility,
    User,
    UserReport,
)
from routes import admin_report_routes, report_routes
from security import create_access_token


class ReportManagementAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        for model in (
            User,
            HealthcareFacility,
            Conversation,
            ConversationMessage,
            UserReport,
        ):
            model.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        for model in (
            UserReport,
            ConversationMessage,
            Conversation,
            HealthcareFacility,
            User,
        ):
            model.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(UserReport).delete()
        self.db.query(ConversationMessage).delete()
        self.db.query(Conversation).delete()
        self.db.query(HealthcareFacility).delete()
        self.db.query(User).delete()
        self.user = User(
            full_name="Report User",
            email="report-user@example.test",
            password_hash="unused",
            role="user",
        )
        self.other_user = User(
            full_name="Other User",
            email="other-report-user@example.test",
            password_hash="unused",
            role="user",
        )
        self.admin = User(
            full_name="Report Admin",
            email="report-admin@example.test",
            password_hash="unused",
            role="admin",
        )
        self.facility = HealthcareFacility(
            name="Rural Health Center",
            facility_type="Health Center",
            district="Dhaka",
            upazila="Savar",
            area_name="Test Area",
        )
        self.db.add_all([self.user, self.other_user, self.admin, self.facility])
        self.db.commit()
        self.conversation = Conversation(user_id=self.user.id, title="My question")
        self.other_conversation = Conversation(
            user_id=self.other_user.id,
            title="Other question",
        )
        self.second_conversation = Conversation(
            user_id=self.user.id,
            title="Another question",
        )
        self.db.add_all([
            self.conversation,
            self.other_conversation,
            self.second_conversation,
        ])
        self.db.commit()
        self.message = ConversationMessage(
            conversation_id=self.conversation.id,
            role="assistant",
            content="Health information answer",
        )
        self.other_message = ConversationMessage(
            conversation_id=self.other_conversation.id,
            role="assistant",
            content="Another user's answer",
        )
        self.second_message = ConversationMessage(
            conversation_id=self.second_conversation.id,
            role="assistant",
            content="Another answer in my conversation",
        )
        self.db.add_all([self.message, self.other_message, self.second_message])
        self.db.commit()

        self.user_token = create_access_token({"sub": str(self.user.id)})
        self.other_token = create_access_token({"sub": str(self.other_user.id)})
        self.admin_token = create_access_token({"sub": str(self.admin.id)})
        app = FastAPI()
        app.include_router(report_routes.router)
        app.include_router(admin_report_routes.router)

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

    @staticmethod
    def headers(token):
        return {"Authorization": f"Bearer {token}"}

    @staticmethod
    def payload(**values):
        return {
            "report_type": "incorrect_ai_information",
            "description": "The answer contains an incorrect detail.",
            **values,
        }

    def create_report(self, token=None, **values):
        token = self.user_token if token is None else token
        return self.client.post(
            "/api/reports/",
            json=self.payload(**values),
            headers=self.headers(token),
        )

    def test_valid_ai_report_and_facility_report(self):
        ai = self.create_report(
            conversation_id=self.conversation.id,
            message_id=self.message.id,
        )
        facility = self.create_report(
            report_type="outdated_facility_information",
            facility_id=self.facility.id,
        )

        self.assertEqual(201, ai.status_code)
        self.assertEqual("incorrect_ai_information", ai.json()["report_category"])
        self.assertEqual(self.conversation.id, ai.json()["conversation_id"])
        self.assertEqual(201, facility.status_code)
        self.assertEqual("outdated_facility_information", facility.json()["report_type"])
        self.assertEqual(self.facility.id, facility.json()["facility"]["id"])

    def test_message_alone_infers_its_conversation(self):
        response = self.create_report(message_id=self.message.id)
        self.assertEqual(201, response.status_code)
        self.assertEqual(self.conversation.id, response.json()["conversation_id"])

    def test_invalid_category_and_facility_are_rejected(self):
        invalid_category = self.create_report(report_type="something_else")
        invalid_facility = self.create_report(facility_id=987654)
        self.assertEqual(422, invalid_category.status_code)
        self.assertEqual(404, invalid_facility.status_code)

    def test_cross_user_context_and_mismatched_message_are_rejected(self):
        foreign_conversation = self.create_report(
            conversation_id=self.other_conversation.id,
        )
        foreign_message = self.create_report(message_id=self.other_message.id)
        mismatched = self.create_report(
            conversation_id=self.conversation.id,
            message_id=self.second_message.id,
        )
        self.assertEqual(404, foreign_conversation.status_code)
        self.assertEqual(404, foreign_message.status_code)
        self.assertEqual(422, mismatched.status_code)

    def test_report_history_retrieval_and_ownership(self):
        own = self.create_report()
        other = self.create_report(token=self.other_token)
        own_id, other_id = own.json()["id"], other.json()["id"]

        history = self.client.get("/api/reports/", headers=self.headers(self.user_token))
        self.assertEqual(200, history.status_code)
        self.assertEqual([own_id], [item["id"] for item in history.json()["reports"]])
        self.assertEqual(200, self.client.get(
            f"/api/reports/{own_id}", headers=self.headers(self.user_token)
        ).status_code)
        self.assertEqual(404, self.client.get(
            f"/api/reports/{other_id}", headers=self.headers(self.user_token)
        ).status_code)
        self.assertEqual(401, self.client.get("/api/reports/").status_code)

    def test_only_owner_can_delete_pending_report(self):
        own_id = self.create_report().json()["id"]
        other_id = self.create_report(token=self.other_token).json()["id"]
        self.assertEqual(404, self.client.delete(
            f"/api/reports/{other_id}", headers=self.headers(self.user_token)
        ).status_code)
        response = self.client.delete(
            f"/api/reports/{own_id}", headers=self.headers(self.user_token)
        )
        self.assertEqual(200, response.status_code)
        self.assertIsNone(self.db.get(UserReport, own_id))

    def test_reviewed_report_cannot_be_deleted_by_user(self):
        report_id = self.create_report().json()["id"]
        reviewed = self.client.patch(
            f"/api/admin/reports/{report_id}",
            json={"status": "reviewed", "admin_note": "Reviewed."},
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(200, reviewed.status_code)
        deleted = self.client.delete(
            f"/api/reports/{report_id}", headers=self.headers(self.user_token)
        )
        self.assertEqual(409, deleted.status_code)

    def test_admin_review_list_and_detail_include_report_context(self):
        report = self.create_report(
            report_type="outdated_facility_information",
            facility_id=self.facility.id,
            conversation_id=self.conversation.id,
            message_id=self.message.id,
        )
        report_id = report.json()["id"]
        listing = self.client.get(
            "/api/admin/reports/", headers=self.headers(self.admin_token)
        )
        detail = self.client.get(
            f"/api/admin/reports/{report_id}",
            headers=self.headers(self.admin_token),
        )
        self.assertEqual(200, listing.status_code)
        self.assertEqual(200, detail.status_code)
        listed = listing.json()["reports"][0]
        self.assertEqual("outdated_facility_information", listed["report_category"])
        self.assertEqual(self.facility.id, listed["facility"]["id"])
        self.assertEqual(self.conversation.id, listed["conversation"]["id"])
        self.assertEqual(self.message.id, listed["message"]["id"])
        self.assertEqual("pending", detail.json()["status"])
        self.assertIn("admin_note", detail.json())

    def test_general_users_cannot_access_admin_report_management(self):
        report_id = self.create_report().json()["id"]

        listing = self.client.get(
            "/api/admin/reports/", headers=self.headers(self.user_token)
        )
        detail = self.client.get(
            f"/api/admin/reports/{report_id}",
            headers=self.headers(self.user_token),
        )
        update = self.client.patch(
            f"/api/admin/reports/{report_id}",
            json={"status": "resolved", "admin_note": "Not an admin."},
            headers=self.headers(self.user_token),
        )

        self.assertEqual(403, listing.status_code)
        self.assertEqual(403, detail.status_code)
        self.assertEqual(403, update.status_code)


if __name__ == "__main__":
    unittest.main()
