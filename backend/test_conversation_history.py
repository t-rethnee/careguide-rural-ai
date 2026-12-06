"""Backend API tests for user-owned assistant conversation history."""

import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import ai_service
from database import get_db
from dependencies import get_current_user
from models import Conversation, ConversationMessage, User
from routes import ai_routes
from security import create_access_token


class ConversationHistoryAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        User.__table__.create(cls.engine)
        Conversation.__table__.create(cls.engine)
        ConversationMessage.__table__.create(cls.engine)
        cls.SessionFactory = sessionmaker(bind=cls.engine, expire_on_commit=False)

    @classmethod
    def tearDownClass(cls):
        ConversationMessage.__table__.drop(cls.engine)
        Conversation.__table__.drop(cls.engine)
        User.__table__.drop(cls.engine)
        cls.engine.dispose()

    def setUp(self):
        self.db = self.SessionFactory()
        self.db.query(ConversationMessage).delete()
        self.db.query(Conversation).delete()
        self.db.query(User).delete()
        self.user = User(
            full_name="Test User",
            email="user@example.test",
            password_hash="unused",
            role="user",
        )
        self.other_user = User(
            full_name="Other User",
            email="other@example.test",
            password_hash="unused",
            role="user",
        )
        self.db.add_all([self.user, self.other_user])
        self.db.commit()
        self.user_token = create_access_token({"sub": str(self.user.id)})
        self.other_token = create_access_token({"sub": str(self.other_user.id)})

        app = FastAPI()
        app.include_router(ai_routes.router)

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

    def headers(self, token):
        return {"Authorization": f"Bearer {token}"}

    def post_chat(self, question="What should I do?", token="self", **payload):
        body = {"question": question, **payload}
        headers = {} if token is None else self.headers(
            self.user_token if token == "self" else token
        )
        return self.client.post(
            "/api/assistant/chat",
            json=body,
            headers=headers,
        )

    def test_new_chat_creates_conversation_and_saves_both_messages(self):
        answer = "Care guidance.\n\nSources: verified guide, page 2"
        with patch.object(ai_routes, "generate_healthcare_response", return_value=answer):
            response = self.post_chat("What should I do?")

        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertIn("conversation_id", body)
        self.assertEqual(answer, body["answer"])

        conversation = self.db.get(Conversation, body["conversation_id"])
        self.assertEqual(self.user.id, conversation.user_id)
        self.assertEqual("What should I do?", conversation.title)
        messages = (
            self.db.query(ConversationMessage)
            .filter_by(conversation_id=conversation.id)
            .order_by(ConversationMessage.id)
            .all()
        )
        self.assertEqual(["user", "assistant"], [message.role for message in messages])
        self.assertEqual("What should I do?", messages[0].content)
        self.assertEqual(answer, messages[1].content)

    def test_continuation_appends_messages_to_existing_conversation(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="First answer"):
            first = self.post_chat("First question")
        conversation_id = first.json()["conversation_id"]

        with patch.object(
            ai_routes,
            "generate_healthcare_response",
            return_value="Follow-up answer",
        ) as generate:
            second = self.post_chat(
                "A follow-up?",
                conversation_id=conversation_id,
            )

        self.assertEqual(200, second.status_code)
        self.assertEqual(conversation_id, second.json()["conversation_id"])
        generate.assert_called_once_with(
            "A follow-up?",
            conversation_history=[
                {"role": "user", "content": "First question"},
                {"role": "assistant", "content": "First answer"},
            ],
        )
        self.assertEqual(
            4,
            self.db.query(ConversationMessage)
            .filter_by(conversation_id=conversation_id)
            .count(),
        )

    def test_continuation_updates_conversation_updated_at(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="First answer"):
            created = self.post_chat("First question")
        conversation_id = created.json()["conversation_id"]
        self.db.expire_all()
        previous_updated_at = self.db.get(Conversation, conversation_id).updated_at
        expected_updated_at = datetime.now(timezone.utc) + timedelta(days=1)

        with patch.object(ai_routes, "datetime") as clock, patch.object(
            ai_routes,
            "generate_healthcare_response",
            return_value="Follow-up answer",
        ):
            clock.now.return_value = expected_updated_at
            response = self.post_chat(
                "Follow-up question",
                conversation_id=conversation_id,
            )

        self.assertEqual(200, response.status_code)
        self.db.expire_all()
        updated_at = self.db.get(Conversation, conversation_id).updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        if previous_updated_at.tzinfo is None:
            previous_updated_at = previous_updated_at.replace(tzinfo=timezone.utc)

        self.assertEqual(expected_updated_at, updated_at)
        self.assertGreater(updated_at, previous_updated_at)

    def test_conversation_listing_is_user_scoped_paginated_and_newest_first(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="Answer"):
            first = self.post_chat("First conversation")
            second = self.post_chat("Second conversation")
            other = self.post_chat("Private conversation", token=self.other_token)

        response = self.client.get(
            "/api/assistant/conversations?offset=0&limit=1",
            headers=self.headers(self.user_token),
        )
        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual(2, body["total"])
        self.assertEqual(1, len(body["conversations"]))
        self.assertEqual(second.json()["conversation_id"], body["conversations"][0]["id"])
        self.assertNotEqual(other.json()["conversation_id"], body["conversations"][0]["id"])
        self.assertNotEqual(first.json()["conversation_id"], body["conversations"][0]["id"])

    def test_retrieve_returns_full_history_and_existing_source_text(self):
        answer = "Answer\n\nতথ্যসূত্র: verified source"
        with patch.object(ai_routes, "generate_healthcare_response", return_value=answer):
            response = self.post_chat("Question")
        conversation_id = response.json()["conversation_id"]

        history = self.client.get(
            f"/api/assistant/conversations/{conversation_id}",
            headers=self.headers(self.user_token),
        )
        self.assertEqual(200, history.status_code)
        self.assertEqual(answer, history.json()["messages"][1]["content"])
        self.assertEqual(["user", "assistant"], [m["role"] for m in history.json()["messages"]])

    def test_delete_removes_owned_conversation_and_messages(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="Answer"):
            response = self.post_chat("Delete me")
        conversation_id = response.json()["conversation_id"]

        deleted = self.client.delete(
            f"/api/assistant/conversations/{conversation_id}",
            headers=self.headers(self.user_token),
        )
        self.assertEqual(200, deleted.status_code)
        self.assertIsNone(self.db.get(Conversation, conversation_id))
        self.assertEqual(
            0,
            self.db.query(ConversationMessage)
            .filter_by(conversation_id=conversation_id)
            .count(),
        )

    def test_other_users_cannot_retrieve_delete_or_continue_conversation(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="Answer"):
            response = self.post_chat("Private to me")
        conversation_id = response.json()["conversation_id"]

        get_response = self.client.get(
            f"/api/assistant/conversations/{conversation_id}",
            headers=self.headers(self.other_token),
        )
        delete_response = self.client.delete(
            f"/api/assistant/conversations/{conversation_id}",
            headers=self.headers(self.other_token),
        )
        with patch.object(ai_routes, "generate_healthcare_response") as generate:
            continue_response = self.post_chat(
                "Try to continue?",
                token=self.other_token,
                conversation_id=conversation_id,
            )

        self.assertEqual(404, get_response.status_code)
        self.assertEqual(404, delete_response.status_code)
        self.assertEqual(404, continue_response.status_code)
        generate.assert_not_called()
        self.assertIsNotNone(self.db.get(Conversation, conversation_id))

    def test_chat_and_history_reject_unauthenticated_requests(self):
        chat = self.post_chat(token=None)
        listing = self.client.get("/api/assistant/conversations")
        self.assertIn(chat.status_code, (401, 403))
        self.assertIn(listing.status_code, (401, 403))

    def test_faq_uses_shared_rag_service_and_returns_only_provided_sources(self):
        result = {
            "answer": "RAG verified answer",
            "sources": [{"name": "Approved guide", "url": None, "pages": [3]}],
        }
        with patch.object(ai_routes, "generate_healthcare_response", return_value=result) as generate:
            response = self.client.post(
                "/api/assistant/faq",
                json={"question": "ডায়রিয়া হলে কী করণীয়?"},
                headers=self.headers(self.user_token),
            )

        self.assertEqual(200, response.status_code)
        self.assertEqual(result, response.json())
        generate.assert_called_once_with("ডায়রিয়া হলে কী করণীয়?", include_sources=True)
        self.assertEqual(0, self.db.query(Conversation).count())

    def test_different_faq_questions_are_sent_to_rag_separately(self):
        questions = ["ডেঙ্গুর সাধারণ লক্ষণ কী?", "শিশুর নিউমোনিয়ার লক্ষণ কী কী?"]
        answers = [{"answer": "Answer one", "sources": []}, {"answer": "Answer two", "sources": []}]
        with patch.object(ai_routes, "generate_healthcare_response", side_effect=answers) as generate:
            responses = [
                self.client.post(
                    "/api/assistant/faq",
                    json={"question": question},
                    headers=self.headers(self.user_token),
                )
                for question in questions
            ]

        self.assertEqual([200, 200], [response.status_code for response in responses])
        self.assertEqual(["Answer one", "Answer two"], [response.json()["answer"] for response in responses])
        self.assertEqual(
            [((question,), {"include_sources": True}) for question in questions],
            generate.call_args_list,
        )

    def test_faq_returns_safe_fallback_without_fabricated_sources(self):
        fallback = {"answer": ai_service.get_insufficient_information_response(), "sources": []}
        with patch.object(ai_routes, "generate_healthcare_response", return_value=fallback):
            response = self.client.post(
                "/api/assistant/faq",
                json={"question": "Unsupported health question"},
                headers=self.headers(self.user_token),
            )

        self.assertEqual(200, response.status_code)
        self.assertEqual(fallback, response.json())

    def test_faq_requires_authentication(self):
        response = self.client.post(
            "/api/assistant/faq",
            json={"question": "What are common symptoms?"},
        )

        self.assertIn(response.status_code, (401, 403))

    def test_gemini_failure_does_not_create_conversation_or_messages(self):
        with patch.object(
            ai_routes,
            "generate_healthcare_response",
            side_effect=RuntimeError("upstream failed"),
        ):
            response = self.post_chat("Do not persist this")

        self.assertEqual(502, response.status_code)
        self.assertEqual(0, self.db.query(Conversation).count())
        self.assertEqual(0, self.db.query(ConversationMessage).count())

    def test_failed_continuation_does_not_append_a_user_only_turn(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="Answer"):
            created = self.post_chat("First turn")
        conversation_id = created.json()["conversation_id"]

        with patch.object(
            ai_routes,
            "generate_healthcare_response",
            side_effect=RuntimeError("upstream failed"),
        ):
            failed = self.post_chat("Failed follow-up", conversation_id=conversation_id)

        self.assertEqual(502, failed.status_code)
        messages = (
            self.db.query(ConversationMessage)
            .filter_by(conversation_id=conversation_id)
            .order_by(ConversationMessage.id)
            .all()
        )
        self.assertEqual(2, len(messages))
        self.assertEqual(["First turn", "Answer"], [message.content for message in messages])

    def test_database_commit_failure_rolls_back_both_messages_and_conversation(self):
        with patch.object(ai_routes, "generate_healthcare_response", return_value="Answer"), patch.object(
            Session,
            "commit",
            side_effect=RuntimeError("database unavailable"),
        ):
            response = self.post_chat("Do not leave partial data")

        self.assertEqual(503, response.status_code)
        self.assertEqual(0, self.db.query(Conversation).count())
        self.assertEqual(0, self.db.query(ConversationMessage).count())

    def test_existing_chat_contract_and_rag_answer_are_preserved(self):
        answer = "RAG response in Bangla.\n\nSources: verified page 4"
        with patch.object(ai_routes, "generate_healthcare_response", return_value=answer) as generate:
            response = self.post_chat("Use the existing RAG response")

        generate.assert_called_once_with("Use the existing RAG response")
        self.assertEqual(200, response.status_code)
        self.assertEqual(answer, response.json()["answer"])
        self.assertIsInstance(response.json()["conversation_id"], int)

    def test_rag_generation_keeps_verified_context_and_adds_prior_turns(self):
        gemini_response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {
                "candidates": [
                    {"content": {"parts": [{"text": "Grounded Bangla answer"}]}}
                ]
            },
        )
        retrieved = [
            {
                "source_title": "Verified Guide",
                "source_url": "https://example.test/guide",
                "page_number": 4,
                "content": "Verified rural healthcare guidance.",
            }
        ]
        with patch.object(ai_service, "search_relevant_documents", return_value=retrieved), patch.object(
            ai_service, "has_sufficient_information", return_value=True
        ), patch.object(ai_service, "print_search_results"), patch.object(
            ai_service.requests, "post", return_value=gemini_response
        ) as post:
            answer = ai_service.generate_healthcare_response(
                "What about children?",
                conversation_history=[
                    {"role": "user", "content": "My question about a fever"},
                    {"role": "assistant", "content": "Earlier grounded answer"},
                ],
            )

        prompt = post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"]
        self.assertIn("Verified rural healthcare guidance.", prompt)
        self.assertIn("User: My question about a fever", prompt)
        self.assertIn("Assistant: Earlier grounded answer", prompt)
        self.assertIn("What about children?", prompt)
        self.assertIn("Verified Guide", answer)

    def test_faq_rag_result_returns_source_metadata_separately(self):
        gemini_response = SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"candidates": [{"content": {"parts": [{"text": "Grounded answer"}]}}]},
        )
        retrieved = [{
            "source_title": "Approved guide",
            "source_url": "https://example.test/approved",
            "page_number": 2,
            "content": "Verified information.",
        }]
        with patch.object(ai_service, "search_relevant_documents", return_value=retrieved), patch.object(
            ai_service, "has_sufficient_information", return_value=True
        ), patch.object(ai_service, "print_search_results"), patch.object(
            ai_service.requests, "post", return_value=gemini_response
        ):
            result = ai_service.generate_healthcare_response("A FAQ question", include_sources=True)

        self.assertEqual("Grounded answer", result["answer"])
        self.assertEqual([{"name": "Approved guide", "url": "https://example.test/approved", "pages": [2]}], result["sources"])

    def test_faq_rag_result_returns_fallback_without_sources_when_unavailable(self):
        with patch.object(ai_service, "search_relevant_documents", return_value=[]), patch.object(
            ai_service, "has_sufficient_information", return_value=False
        ):
            result = ai_service.generate_healthcare_response("No relevant information", include_sources=True)

        self.assertEqual(ai_service.get_insufficient_information_response(), result["answer"])
        self.assertEqual([], result["sources"])


if __name__ == "__main__":
    unittest.main()
