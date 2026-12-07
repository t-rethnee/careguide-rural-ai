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

from prescription_service import (  # noqa: E402
    extract_prescription_ocr,
    generate_bangla_prescription_explanation,
)
from schemas import PrescriptionVerification  # noqa: E402


class PrescriptionOCRUncertaintyTests(unittest.TestCase):
    def setUp(self):
        image = Image.new("RGB", (8, 8), color="white")
        image_buffer = BytesIO()
        image.save(image_buffer, format="PNG")
        self.image_bytes = image_buffer.getvalue()

    def extract_with_mocked_gemini(self, medicine, prescription_text="[UNCLEAR]", unreadable_text=None):
        response = Mock()
        response.json.return_value = {
            "candidates": [{
                "content": {
                    "parts": [{
                        "text": json.dumps({
                            "prescription_text": prescription_text,
                            "medicines": [medicine],
                            "other_instructions": [],
                            "unreadable_text": unreadable_text or ["[UNCLEAR]"],
                            "uncertain_fields": [],
                        })
                    }]
                }
            }]
        }

        classification_response = Mock()
        classification_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": json.dumps({
                "classification": "prescription",
                "readable": True,
            })}]}}]
        }
        with patch(
            "prescription_service.requests.post",
            side_effect=[classification_response, response],
        ) as post:
            result = extract_prescription_ocr(self.image_bytes, "mock-prescription.png")

        self.assertEqual(post.call_count, 2)
        return result

    def assert_uncertain_value_is_cleared(self, field, guessed_value):
        medicine = {
            "medicine_name": "Readable medicine",
            "strength": "250 mg",
            "instructions": "1-0-1",
            "duration": "5 days",
            "uncertain_fields": [field],
        }
        medicine[field] = guessed_value

        result = self.extract_with_mocked_gemini(medicine).medicines[0]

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

        result = self.extract_with_mocked_gemini(medicine).medicines[0]

        self.assertEqual(result.medicine_name, "Readable medicine")
        self.assertIsNone(result.strength)
        self.assertIsNone(result.instructions)
        self.assertEqual(result.duration, "5 days")
        self.assertIn("strength", result.uncertain_fields)
        self.assertIn("instructions", result.uncertain_fields)

    def test_mixed_language_terms_numbers_and_dosage_are_preserved_verbatim(self):
        transcription = "Tab. Napa 500 mg\nখাবারের পরে 1-0-1"
        medicine = {
            "medicine_name": "Tab. Napa",
            "strength": "500 mg",
            "instructions": "খাবারের পরে 1-0-1",
            "duration": "5 days",
            "uncertain_fields": [],
        }

        result = self.extract_with_mocked_gemini(medicine, prescription_text=transcription)

        self.assertEqual(result.prescription_text, transcription)
        self.assertEqual(result.medicines[0].medicine_name, "Tab. Napa")
        self.assertEqual(result.medicines[0].strength, "500 mg")
        self.assertEqual(result.medicines[0].instructions, "খাবারের পরে 1-0-1")
        self.assertEqual(result.medicines[0].duration, "5 days")

    def test_readable_bangla_handwriting_is_preserved_verbatim(self):
        handwritten_bangla = "খাবারের পরে পানি দিয়ে খান"
        medicine = {
            "medicine_name": "Napa",
            "strength": "500 mg",
            "instructions": handwritten_bangla,
            "duration": "5 দিন",
            "uncertain_fields": [],
        }

        result = self.extract_with_mocked_gemini(
            medicine,
            prescription_text=f"Napa 500 mg\n{handwritten_bangla}\n5 দিন",
        )

        self.assertEqual(result.prescription_text, f"Napa 500 mg\n{handwritten_bangla}\n5 দিন")
        self.assertEqual(result.medicines[0].instructions, handwritten_bangla)
        self.assertEqual(result.medicines[0].duration, "5 দিন")

    def test_english_product_name_is_not_rewritten_by_response_handling(self):
        medicine = {
            "medicine_name": "Cotton Bud",
            "strength": None,
            "instructions": None,
            "duration": None,
            "uncertain_fields": ["strength", "instructions", "duration"],
        }

        result = self.extract_with_mocked_gemini(medicine).medicines[0]

        self.assertEqual(result.medicine_name, "Cotton Bud")

    def test_hindi_ocr_response_is_removed_and_marked_uncertain(self):
        hindi_text = "दवा खाने के बाद"
        medicine = {
            "medicine_name": "Napa",
            "strength": "500 mg",
            "instructions": hindi_text,
            "duration": "5 दिन",
            "uncertain_fields": [],
        }

        result = self.extract_with_mocked_gemini(
            medicine,
            prescription_text=f"Napa 500 mg {hindi_text}",
            unreadable_text=[hindi_text],
        )

        self.assertIsNone(result.medicines[0].instructions)
        self.assertIsNone(result.medicines[0].duration)
        self.assertIn("instructions", result.medicines[0].uncertain_fields)
        self.assertIn("duration", result.medicines[0].uncertain_fields)
        self.assertEqual(result.prescription_text, "")
        self.assertIn("prescription_text", result.uncertain_fields)
        self.assertNotIn(hindi_text, result.unreadable_text)
        self.assertTrue(all("द" not in value for value in result.unreadable_text))

    def test_prompt_requires_verbatim_mixed_language_extraction(self):
        response = Mock()
        response.json.return_value = {
            "candidates": [{
                "content": {"parts": [{"text": json.dumps({
                    "prescription_text": "Cotton Bud",
                    "medicines": [],
                    "other_instructions": [],
                    "unreadable_text": [],
                    "uncertain_fields": [],
                })}]}
            }]
        }

        classification_response = Mock()
        classification_response.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": json.dumps({
                "classification": "prescription",
                "readable": True,
            })}]}}]
        }
        with patch(
            "prescription_service.requests.post",
            side_effect=[classification_response, response],
        ) as post:
            extract_prescription_ocr(self.image_bytes, "mock-prescription.png")

        prompt = " ".join(post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"].split())
        self.assertIn('transcribe "Cotton Bud" as "Cotton Bud"', prompt)
        self.assertIn('"Tab. Napa 500 mg"', prompt)
        self.assertIn("Never translate English into Bengali", prompt)
        self.assertIn("Supported output languages are Bangla and English only", prompt)
        self.assertIn("Never translate Bangla into Hindi", prompt)
        self.assertIn("Only Bangla Unicode and Latin-script English are supported output scripts", prompt)
        self.assertIn("If the original script or language cannot be identified confidently", prompt)
        self.assertIn("Preserve Bangla text in standard Bangla Unicode", prompt)
        self.assertIn("standard Bangla Unicode script", prompt)
        self.assertIn("base characters, vowel signs, diacritics, and conjunct characters", prompt)
        self.assertIn("Do not apply spelling correction", prompt)
        self.assertIn("do not produce a plausible replacement", prompt)
        self.assertIn("transliterate Bangla into English letters", prompt)
        self.assertIn("return null for that field", prompt)
        self.assertIn("numbers, decimal points, units, symbols, and dosage notation exactly", prompt)

    def test_unclear_word_remains_unreadable_and_structured_field_is_null(self):
        medicine = {
            "medicine_name": "Napa",
            "strength": "500 mg",
            "instructions": None,
            "duration": "5 days",
            "uncertain_fields": ["instructions"],
        }

        result = self.extract_with_mocked_gemini(
            medicine,
            prescription_text="Napa 500 mg [অস্পষ্ট]",
            unreadable_text=["অস্পষ্ট বাংলা শব্দ"],
        )

        self.assertEqual(result.medicines[0].medicine_name, "Napa")
        self.assertIsNone(result.medicines[0].instructions)
        self.assertIn("instructions", result.medicines[0].uncertain_fields)
        self.assertEqual(result.unreadable_text, ["অস্পষ্ট বাংলা শব্দ"])

    def test_explanation_prompt_keeps_english_medicine_terms_verbatim(self):
        response = Mock()
        response.json.return_value = {
            "candidates": [{
                "content": {"parts": [{"text": json.dumps({
                    "explanation_bangla": "Tab. Napa 500 mg — নির্দেশটি বাংলায় ব্যাখ্যা।",
                    "medicine_explanations": ["Tab. Napa 500 mg — নির্দেশটি বাংলায় ব্যাখ্যা।"],
                })}]}
            }]
        }
        verified = PrescriptionVerification.model_validate({
            "medicines": [{
                "medicine_name": "Tab. Napa",
                "strength": "500 mg",
                "instructions": "1-0-1",
                "duration": "5 days",
                "uncertain_fields": [],
            }],
            "other_instructions": [],
            "confirmed": True,
        })

        with patch("prescription_service.requests.post", return_value=response) as post:
            result = generate_bangla_prescription_explanation(verified)

        prompt = " ".join(post.call_args.kwargs["json"]["contents"][0]["parts"][0]["text"].split())
        self.assertIn("Keep every medicine name, brand name, generic name", prompt)
        self.assertIn("Never translate, transliterate, respell", prompt)
        self.assertIn('"medicine_name": "Tab. Napa"', prompt)
        self.assertIn('"strength": "500 mg"', prompt)
        self.assertIn('"instructions": "1-0-1"', prompt)
        self.assertIn('"duration": "5 days"', prompt)
        self.assertTrue(result.medicine_explanations[0].startswith("Tab. Napa 500 mg"))
        self.assertIn("1-0-1", result.medicine_explanations[0])


if __name__ == "__main__":
    unittest.main()
