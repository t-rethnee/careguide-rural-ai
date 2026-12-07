"""Focused tests for prescription image validation using generated temporary images."""

import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image


# The application modules use backend-local absolute imports (for example,
# ``from ai_service import ...``), so make that directory importable in this test.
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from prescription_service import (  # noqa: E402
    MAX_PRESCRIPTION_SIZE,
    PrescriptionServiceError,
    validate_prescription_image,
)


class ValidatePrescriptionImageTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def save_image(self, name, image, image_format, **save_options):
        path = self.temp_path / name
        image.save(path, format=image_format, **save_options)
        return path.read_bytes(), str(path)

    def test_valid_jpg_passes_validation(self):
        image = Image.new("RGB", (8, 8), color="white")
        image_bytes, filename = self.save_image("valid.jpg", image, "JPEG")

        self.assertEqual(validate_prescription_image(image_bytes, filename), "image/jpeg")

    def test_valid_jpeg_passes_validation(self):
        image = Image.new("RGB", (8, 8), color="white")
        image_bytes, filename = self.save_image("valid.jpeg", image, "JPEG")

        self.assertEqual(validate_prescription_image(image_bytes, filename), "image/jpeg")

    def test_valid_png_passes_validation(self):
        image = Image.new("RGB", (8, 8), color="white")
        image_bytes, filename = self.save_image("valid.png", image, "PNG")

        self.assertEqual(validate_prescription_image(image_bytes, filename), "image/png")

    def test_corrupted_image_is_rejected(self):
        path = self.temp_path / "corrupt.jpg"
        path.write_bytes(b"\xff\xd8\xffnot a decodable jpeg")

        with self.assertRaises(PrescriptionServiceError):
            validate_prescription_image(path.read_bytes(), str(path))

    def test_mismatched_extension_and_format_are_rejected(self):
        image = Image.new("RGB", (8, 8), color="white")
        path = self.temp_path / "actually_png.jpg"
        image.save(path, format="PNG")

        with self.assertRaises(ValueError):
            validate_prescription_image(path.read_bytes(), str(path))

    def test_animated_png_is_rejected(self):
        first_frame = Image.new("RGB", (8, 8), color="white")
        second_frame = Image.new("RGB", (8, 8), color="black")
        image_bytes, filename = self.save_image(
            "animated.png",
            first_frame,
            "PNG",
            save_all=True,
            append_images=[second_frame],
            duration=100,
            loop=0,
        )

        with self.assertRaisesRegex(PrescriptionServiceError, "multi-frame"):
            validate_prescription_image(image_bytes, filename)

    def test_image_over_10_mb_is_rejected(self):
        path = self.temp_path / "oversized.jpg"
        image_bytes = b"\xff\xd8\xff" + b"\x00" * MAX_PRESCRIPTION_SIZE
        path.write_bytes(image_bytes)

        with self.assertRaisesRegex(ValueError, "10 MB"):
            validate_prescription_image(path.read_bytes(), str(path))


if __name__ == "__main__":
    unittest.main()
