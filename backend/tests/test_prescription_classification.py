"""Mocked tests for conservative prescription image classification."""

import asyncio
import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw
from fastapi import HTTPException
from starlette.datastructures import UploadFile


BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import prescription_service  # noqa: E402
from prescription_service import (  # noqa: E402
    PrescriptionClassificationError,
    PrescriptionServiceError,
    extract_prescription_ocr,
)
from routes.prescription_routes import upload_prescription_image  # noqa: E402


def gemini_response(result):
    response = Mock()
    response.json.return_value = {
        "candidates": [{
            "content": {"parts": [{"text": json.dumps(result)}]}
        }]
    }
    return response


class PrescriptionImageClassificationTests(unittest.TestCase):
    def setUp(self):
        image = Image.new("RGB", (480, 320), color="white")
        draw = ImageDraw.Draw(image)
        draw.text((24, 24), "DEMO CLINIC", fill="black")
        draw.text((24, 72), "Rx", fill="black")
        draw.text((24, 120), "Tab. Sample 10 mg", fill="black")
        draw.text((24, 168), "1-0-1 for 3 days", fill="black")
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        self.image_bytes = buffer.getvalue()
        self.filename = "temporary-image.png"

    def run_classification(self, classification, readable=True):
        classifier = gemini_response({
            "classification": classification,
            "readable": readable,
        })
        ocr = gemini_response({
            "prescription_text": "Rx Tab. Sample",
            "medicines": [{
                "medicine_name": "Tab. Sample",
                "strength": "10 mg",
                "instructions": "1-0-1",
                "duration": "3 days",
                "uncertain_fields": [],
            }],
            "other_instructions": [],
            "unreadable_text": [],
            "uncertain_fields": [],
        })
        with patch.object(
            prescription_service.requests,
            "post",
            side_effect=[classifier, ocr],
        ) as post:
            result = extract_prescription_ocr(self.image_bytes, self.filename)
        return result, post

    def assert_rejected_without_ocr(self, classification, readable, expected_code):
        classifier = gemini_response({
            "classification": classification,
            "readable": readable,
        })
        with patch.object(
            prescription_service.requests,
            "post",
            return_value=classifier,
        ) as post:
            with self.assertRaises(PrescriptionClassificationError) as raised:
                extract_prescription_ocr(self.image_bytes, self.filename)

        self.assertEqual(raised.exception.code, expected_code)
        post.assert_called_once()  # No medicine OCR request follows a rejection.

    def test_valid_readable_prescription_is_classified_then_extracted(self):
        result, post = self.run_classification("prescription", readable=True)

        self.assertEqual(result.medicines[0].medicine_name, "Tab. Sample")
        self.assertEqual(post.call_count, 2)
        classification_prompt = post.call_args_list[0].kwargs["json"]["contents"][0]["parts"][0]["text"]
        self.assertIn("Do not transcribe or return medicine information", classification_prompt)

    def test_landscape_is_rejected_as_not_a_prescription(self):
        self.assert_rejected_without_ocr("not_prescription", True, "NOT_A_PRESCRIPTION")

    def test_selfie_or_unrelated_photo_is_rejected_as_not_a_prescription(self):
        self.assert_rejected_without_ocr("not_prescription", True, "NOT_A_PRESCRIPTION")

    def test_blurry_prescription_is_rejected_as_unreadable(self):
        self.assert_rejected_without_ocr("prescription", False, "UNREADABLE_PRESCRIPTION")

    def test_completely_unreadable_image_fails_closed(self):
        self.assert_rejected_without_ocr("uncertain", False, "UNREADABLE_PRESCRIPTION")

    def test_ambiguous_image_fails_closed(self):
        self.assert_rejected_without_ocr("uncertain", True, "UNREADABLE_PRESCRIPTION")

    def test_invalid_classifier_json_fails_without_running_ocr(self):
        response = gemini_response({"classification": "maybe"})
        with patch.object(prescription_service.requests, "post", return_value=response) as post:
            with self.assertRaises(PrescriptionServiceError):
                extract_prescription_ocr(self.image_bytes, self.filename)
        post.assert_called_once()

    def test_no_readable_ocr_content_returns_unreadable_error(self):
        classifier = gemini_response({
            "classification": "prescription",
            "readable": True,
        })
        empty_ocr = gemini_response({
            "prescription_text": "[UNCLEAR]",
            "medicines": [{
                "medicine_name": None,
                "strength": None,
                "instructions": None,
                "duration": None,
                "uncertain_fields": [],
            }],
            "other_instructions": [],
            "unreadable_text": ["[UNCLEAR]"],
            "uncertain_fields": [],
        })
        with patch.object(
            prescription_service.requests,
            "post",
            side_effect=[classifier, empty_ocr],
        ) as post:
            with self.assertRaises(PrescriptionClassificationError) as raised:
                extract_prescription_ocr(self.image_bytes, self.filename)

        self.assertEqual(raised.exception.code, "UNREADABLE_PRESCRIPTION")
        self.assertEqual(post.call_count, 2)

    def test_route_returns_structured_422_classification_error(self):
        cases = (
            ("NOT_A_PRESCRIPTION", "The uploaded image is not a medical prescription."),
            ("UNREADABLE_PRESCRIPTION", "The prescription image is unclear."),
        )
        for code, message in cases:
            with self.subTest(code=code):
                upload = UploadFile(filename=self.filename, file=BytesIO(self.image_bytes))
                user = SimpleNamespace(id=1)
                classification_error = PrescriptionClassificationError(code, message)

                async def call_route():
                    with patch.object(
                        prescription_service.requests,
                        "post",
                        side_effect=AssertionError(
                            "Route extraction is mocked; no Gemini call expected."
                        ),
                    ), patch(
                        "routes.prescription_routes.validate_prescription_image",
                        return_value="image/png",
                    ), patch(
                        "routes.prescription_routes.extract_prescription_ocr",
                        side_effect=classification_error,
                    ):
                        return await upload_prescription_image(upload, user)

                with self.assertRaises(HTTPException) as raised:
                    asyncio.run(call_route())

                self.assertEqual(raised.exception.status_code, 422)
                self.assertEqual(raised.exception.detail["code"], code)


if __name__ == "__main__":
    unittest.main()
