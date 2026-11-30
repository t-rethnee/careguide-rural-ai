"""Unit tests for safe OCR handling of uncertain prescription fields."""

import json
import sys
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock, patch

from PIL import Image


BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from prescription_service import extract_prescription_ocr  # noqa: E402


class PrescriptionOCRUncertaintyTests(unittest.TestCase):
    def setUp(self):
        image = Image.new("RGB", (8, 8), color="white")
        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")
        self.image_bytes = image_buffer.getvalue()

    def extract_with_mocked_gemini(self, medicine):
        response = Mock()
        response.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "prescription_text": "[UNCLEAR]",
                            "medicines": [medicine],
                            "other_instructions": [],
                            "unreadable_text": ["[UNCLEAR]"],
                            "uncertain_fields": [],
                        })
                    }]
                }
            }]
        }

        with patch("prescription_service.requests.post", return_value=response) as post:
            result = extract_prescription_ocr(self.image_bytes, "mock-prescription.png")

        post.assert_called_once()
        return result.medicines[0]

    def assert_uncertain_value_is_cleared(self, field, guessed_value):
        medicine = {
            "medicine_name": "Readable medicine",
            "strength": "250 mg",
            "instructions": "1-0-1",
            "duration": "5 days",
            "uncertain_fields": [field],
        }
        medicine[field] = guessed_value

        result = self.extract_with_mocked_gemini(medicine)

        self.assertIsNone(getattr(result, field), f"{field} should be null when uncertain")
        self.assertIn(field, result.uncertain_fields)

    def test_unreadable_medicine_name_is_null_and_uncertain(self):
        self.assert_uncertain_value_is_cleared("medicine_name", "PartiallyReadName")

    def test_unclear_medicine_strength_is_null_and_uncertain(self):
        self.assert_uncertain_value_is_cleared("strength", "250? mg")

    def test_unreadable_dosage_instructions_are_null_and_uncertain(self):
        self.assert_uncertain_value_is_cleared("instructions", "1-?-1")

    def test_unclear_duration_is_null_and_uncertain(self):
        self.assert_uncertain_value_is_cleared("duration", "5 or 6 days")

    def test_partially_readable_medicine_keeps_clear_fields_and_clears_unclear_ones(self):
        medicine = {
            "medicine_name": "Readable medicine",
            "strength": "250? mg",
            "instructions": None,
            "duration": "5 days",
            "uncertain_fields": ["strength"],
        }

        result = self.extract_with_mocked_gemini(medicine)

        self.assertEqual(result.medicine_name, "Readable medicine")
        self.assertIsNone(result.strength)
        self.assertIsNone(result.instructions)
        self.assertEqual(result.duration, "5 days")
        self.assertIn("strength", result.uncertain_fields)
        self.assertIn("instructions", result.uncertain_fields)


if __name__ == "__main__":
    unittest.main()
