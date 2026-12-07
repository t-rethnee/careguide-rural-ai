"""Tests for user-facing facility answer formatting."""

import unittest

from routes.ai_routes import FACILITY_SECTION_MARKER, _format_facility_answer
from schemas import FacilitySearchResponse


class FacilityAnswerFormatTests(unittest.TestCase):
    def test_formats_multiple_results_without_database_fields_or_email(self):
        facilities = [
            FacilitySearchResponse(
                id=1,
                name="Enam Medical Hospital (Pvt.) Ltd.",
                facility_type="hospital",
                district="Dhaka",
                upazila="Savar",
                area_name="Savar",
                address="Savar, Savar, Dhaka",
                contact_number="01234567890",
                email="info@example.test",
                matched_services=[
                    {"service_name": "Cardiology", "service_category": "clinical_department"}
                ],
            ),
            FacilitySearchResponse(
                id=2,
                name="Community Clinic",
                facility_type="clinic",
                district="Dhaka",
                upazila="Dhamrai",
                area_name="Dhamrai",
            ),
        ]

        answer = _format_facility_answer(facilities)

        self.assertIn("আপনার খোঁজ অনুযায়ী ২টি হাসপাতাল বা স্বাস্থ্যকেন্দ্র পাওয়া গেছে।", answer)
        self.assertIn("হৃদরোগ বিভাগ (Cardiology)", answer)
        self.assertIn("ঠিকানা: Savar, Dhaka", answer)
        self.assertIn("📞 ফোন: 01234567890", answer)
        self.assertIn("Community Clinic", answer)
        self.assertNotIn("info@example.test", answer)
        self.assertNotIn("clinical_department", answer)
        self.assertNotIn("ডাটাবেসে", answer)
        self.assertTrue(answer.startswith(FACILITY_SECTION_MARKER))

    def test_no_result_message_is_preserved(self):
        answer = _format_facility_answer([])

        self.assertEqual(
            FACILITY_SECTION_MARKER + "\nদুঃখিত, ডাটাবেসে মেলে এমন কোনো স্বাস্থ্যকেন্দ্র পাওয়া যায়নি।",
            answer,
        )


if __name__ == "__main__":
    unittest.main()
