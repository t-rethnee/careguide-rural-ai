import unittest
from types import SimpleNamespace
from unittest.mock import patch

import document_service
import retrieval_service
from routes import admin_knowledge_routes


def fake_chunk():
    return [{"content": "health guidance", "page_number": 1, "chunk_index": 0}]


class FakeQuery:
    def __init__(self, source=None, rows=None):
        self.source = source
        self.rows = rows or []
        self.filters = []
        self.deleted = False

    def filter(self, *conditions):
        self.filters.extend(conditions)
        return self

    def first(self):
        return self.source

    def delete(self, **kwargs):
        self.deleted = True
        return 1

    def join(self, *args):
        return self

    def order_by(self, *args):
        return self

    def limit(self, *args):
        return self

    def all(self):
        return self.rows


class FakeSession:
    def __init__(self, source=None, fail_commit=False):
        self.source = source
        self.fail_commit = fail_commit
        self.committed = False
        self.rolled_back = False
        self.added = []
        self.added_many = []
        self.deleted = []
        self.query_calls = 0

    def add(self, value):
        self.added.append(value)

    def flush(self):
        self.added[0].id = 41

    def add_all(self, values):
        self.added_many.extend(values)

    def query(self, model):
        self.query_calls += 1
        return FakeQuery(source=self.source)

    def commit(self):
        if self.fail_commit:
            raise RuntimeError("database commit failed")
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def refresh(self, value):
        return None

    def delete(self, value):
        self.deleted.append(value)

    def close(self):
        return None


class DocumentAutoApprovalTests(unittest.TestCase):
    def setup_processing(self):
        return patch.multiple(
            document_service,
            extract_pdf_pages=lambda _: [{"page_number": 1, "text": "health guidance"}],
            create_document_chunks=lambda _: fake_chunk(),
            generate_embeddings=lambda _: [[0.1, 0.2]],
        )

    def test_upload_is_approved_with_chunks_in_successful_commit(self):
        db = FakeSession()
        processing = self.setup_processing()
        with processing, patch.object(document_service, "SessionLocal", return_value=db):
            result = document_service.ingest_pdf_document(
                b"pdf", "Guide", "guide.pdf", uploaded_by=7
            )

        self.assertEqual("approved", result["status"])
        self.assertEqual(1, result["total_chunks"])
        self.assertTrue(db.committed)
        self.assertEqual(1, len(db.added_many))
        self.assertEqual(0, db.query_calls)

    def test_processing_failure_never_opens_database_or_approves_source(self):
        db_factory = patch.object(document_service, "SessionLocal")
        with db_factory as session_factory, patch.object(
            document_service, "extract_pdf_pages", side_effect=ValueError("bad PDF")
        ):
            with self.assertRaises(ValueError):
                document_service.ingest_pdf_document(
                    b"pdf", "Guide", "guide.pdf", uploaded_by=7
                )
        session_factory.assert_not_called()

    def test_embedding_failure_never_opens_database_or_approves_source(self):
        with patch.object(
            document_service,
            "extract_pdf_pages",
            return_value=[{"page_number": 1, "text": "health guidance"}],
        ), patch.object(
            document_service, "create_document_chunks", return_value=fake_chunk()
        ), patch.object(
            document_service, "generate_embeddings", side_effect=RuntimeError("embedding failed")
        ), patch.object(document_service, "SessionLocal") as session_factory:
            with self.assertRaisesRegex(RuntimeError, "embedding failed"):
                document_service.ingest_pdf_document(
                    b"pdf", "Guide", "guide.pdf", uploaded_by=7
                )
        session_factory.assert_not_called()

    def test_upload_commit_failure_rolls_back(self):
        db = FakeSession(fail_commit=True)
        with self.setup_processing(), patch.object(
            document_service, "SessionLocal", return_value=db
        ):
            with self.assertRaisesRegex(RuntimeError, "commit failed"):
                document_service.ingest_pdf_document(
                    b"pdf", "Guide", "guide.pdf", uploaded_by=7
                )
        self.assertFalse(db.committed)
        self.assertTrue(db.rolled_back)

    def make_source(self, status="pending"):
        return SimpleNamespace(
            id=12,
            source_title="Guide",
            original_filename="old.pdf",
            source_url=None,
            language="English",
            publisher=None,
            document_type=None,
            status=status,
        )

    def test_replacement_is_approved_with_new_chunks_in_commit(self):
        db = FakeSession(source=self.make_source("pending"))
        with self.setup_processing(), patch.object(
            document_service, "SessionLocal", return_value=db
        ):
            result = document_service.replace_pdf_document(12, b"pdf", "new.pdf")

        self.assertEqual("approved", result["status"])
        self.assertEqual("new.pdf", result["original_filename"])
        self.assertTrue(db.committed)
        self.assertEqual(1, len(db.added_many))

    def test_replacement_commit_failure_rolls_back(self):
        source = self.make_source("approved")
        db = FakeSession(source=source, fail_commit=True)
        with self.setup_processing(), patch.object(
            document_service, "SessionLocal", return_value=db
        ):
            with self.assertRaisesRegex(RuntimeError, "commit failed"):
                document_service.replace_pdf_document(12, b"pdf", "new.pdf")
        self.assertFalse(db.committed)
        self.assertTrue(db.rolled_back)

    def test_retrieval_query_requires_approved_source(self):
        document = SimpleNamespace(
            source_id=41,
            content="health guidance",
            source_title="Guide",
            source_url=None,
            page_number=1,
            chunk_index=0,
        )
        query = FakeQuery(rows=[(document, 0.1)])
        db = SimpleNamespace(query=lambda *args: query, close=lambda: None)
        with patch.object(retrieval_service, "generate_embedding", return_value=[0.1]), patch.object(
            retrieval_service, "SessionLocal", return_value=db
        ):
            results = retrieval_service.search_relevant_documents("health question")

        self.assertEqual(1, len(results))
        self.assertTrue(
            any(
                "approved" in condition.compile().params.values()
                for condition in query.filters
                if hasattr(condition, "compile")
            )
        )

    def test_metadata_edit_and_delete_routes_remain_available(self):
        source = self.make_source("approved")
        db = FakeSession(source=source)
        admin = SimpleNamespace(id=7)
        with patch.object(admin_knowledge_routes, "SessionLocal", return_value=db):
            updated = admin_knowledge_routes.update_healthcare_document(
                12,
                admin_knowledge_routes.KnowledgeSourceUpdate(source_title="Updated Guide"),
                current_admin=admin,
            )
        self.assertEqual("Updated Guide", updated["source_title"])
        self.assertEqual("approved", updated["status"])
        self.assertTrue(db.committed)

        db = FakeSession(source=source)
        with patch.object(admin_knowledge_routes, "SessionLocal", return_value=db):
            deleted = admin_knowledge_routes.delete_healthcare_document(
                12, current_admin=admin
            )
        self.assertEqual(12, deleted["source_id"])
        self.assertEqual([source], db.deleted)
        self.assertTrue(db.committed)


if __name__ == "__main__":
    unittest.main()
