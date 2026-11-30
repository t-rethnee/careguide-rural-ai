"""Image validation and Gemini Vision OCR for prescription images."""

import base64
import json
import warnings
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from pydantic import ValidationError

from ai_service import GEMINI_API_KEY, GEMINI_URL
from schemas import (
    BanglaPrescriptionExplanation,
    PrescriptionOCRResult,
    PrescriptionVerification,
)


MAX_PRESCRIPTION_SIZE = 10 * 1024 * 1024
SUPPORTED_IMAGE_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
_MEDICINE_FIELDS = (
    "medicine_name",
    "strength",
    "instructions",
    "duration",
)

TRANSCRIPTION_PROMPT = """You are a literal transcription OCR system. Transcribe only what is visibly
written in the prescription image, including Bengali and English handwriting. This is an
extraction task, not translation, transliteration, interpretation, medicine identification,
spelling correction, or medical advice.

CRITICAL LANGUAGE AND FIDELITY RULES:
- Preserve the original language and script word by word. A word written in English MUST stay
  in English, with its original spelling. Never translate English into Bengali and never write
  an English word phonetically using Bengali letters.
- Preserve Bengali text in Bengali when it is written in Bengali. For Bangla handwriting,
  carefully distinguish the visible Bangla base characters, vowel signs, diacritics, and
  conjunct characters. Output confidently readable Bangla in standard
  Bangla Unicode script, preserving the written word and its language. Do not output malformed
  character sequences, mix Bangla letters into an English transliteration, or transliterate
  Bangla into English letters.
- Do not use context to repair or autocomplete a Bangla word. Do not apply spelling correction,
  editorial rewriting, or normalization that changes the visible word or its medical meaning.
  If one or more characters make a word uncertain, do not produce a plausible replacement:
  use null for the corresponding structured field and list that field in uncertain_fields;
  for free text, preserve only confidently readable text and put the unclear fragment in
  unreadable_text.
- For mixed-language text, preserve each word in the language and script in which it appears;
  do not convert the whole prescription to one language.
- Copy medicine names, brand names, generic names, product names, medical terms, and common
  prescription words exactly as visible. For example, transcribe "Cotton Bud" as "Cotton Bud",
  never as a Bengali translation or phonetic spelling. Transcribe "Tab. Napa 500 mg" exactly
  as "Tab. Napa 500 mg" when that is what is written.
- Preserve capitalization, punctuation, abbreviations, numbers, decimal points, units, symbols,
  and dosage notation exactly. Do not expand abbreviations or reinterpret notation such as 1-0-1.
- Never guess, autocorrect, complete, or infer an unclear or partially legible word. If a
  structured medicine field cannot be read confidently, return null for that field and add its
  field name to that medicine's uncertain_fields. Put unclear image text in unreadable_text;
  do not replace it with a guessed word.
- Do not add text that is not visible in the image. Keep the original line order and wording.

Return only a JSON object with this exact structure:
{
  "prescription_text": "verbatim transcription in the original language/script",
  "medicines": [{
    "medicine_name": "exact visible text or null",
    "strength": "exact visible text or null",
    "instructions": "exact visible text or null",
    "duration": "exact visible text or null",
    "uncertain_fields": []
  }],
  "other_instructions": [],
  "unreadable_text": [],
  "uncertain_fields": []
}
Use JSON null for any structured field that is not confidently readable and include that
field's name in uncertain_fields. Use arrays for all list fields. Do not add explanations,
commentary, translations, or Markdown fences."""


class PrescriptionServiceError(Exception):
    """Safe service-level failure while contacting or parsing Gemini OCR."""


def validate_prescription_image(image_bytes: bytes, filename: str) -> str:
    """Validate size, extension, signature, and complete image decoding.

    Returns the MIME type to send to Gemini. Raises ValueError for basic upload
    validation failures and PrescriptionServiceError for decode/dependency failures.
    """
    if not image_bytes:
        raise ValueError("Prescription image is empty.")
    if len(image_bytes) > MAX_PRESCRIPTION_SIZE:
        raise ValueError("Prescription image must not exceed 10 MB.")
    if not filename:
        raise ValueError("A filename is required.")

    suffix = Path(filename).suffix.lower()
    mime_type = SUPPORTED_IMAGE_TYPES.get(suffix)
    if mime_type is None:
        raise ValueError("Only JPG, JPEG, and PNG images are supported.")

    is_jpeg = image_bytes.startswith(b"\xff\xd8\xff")
    is_png = image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    if (mime_type == "image/jpeg" and not is_jpeg) or (
        mime_type == "image/png" and not is_png
    ):
        raise ValueError("Image content does not match its file extension.")

    try:
        from PIL import Image, UnidentifiedImageError
    except ImportError as error:
        raise PrescriptionServiceError(
            "Image decoding support is unavailable. Pillow is required."
        ) from error

    try:
        expected_format = "JPEG" if mime_type == "image/jpeg" else "PNG"
        # verify() checks the file structure; reopening and load() forces pixel data
        # decoding and rejects truncated/corrupt image data before Gemini is called.
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(image_bytes)) as image:
                if getattr(image, "n_frames", 1) > 1:
                    raise PrescriptionServiceError(
                        "Animated or multi-frame prescription images are not supported."
                    )
                if image.format != expected_format:
                    raise ValueError("Image format does not match its file extension.")
                image.verify()

            with Image.open(BytesIO(image_bytes)) as image:
                image.load()
    except (
        UnidentifiedImageError,
        OSError,
        SyntaxError,
        ValueError,
        Image.DecompressionBombError,
    ) as error:
        raise PrescriptionServiceError("Prescription image is corrupt or incomplete.") from error
    except Image.DecompressionBombWarning as error:
        raise PrescriptionServiceError("Prescription image dimensions are unsafe.") from error

    return mime_type


def _validate_uncertainty(data: dict[str, Any]) -> dict[str, Any]:
    """Ensure null medicine fields are explicitly marked uncertain."""
    for medicine in data.get("medicines", []):
        uncertain = medicine.setdefault("uncertain_fields", [])
        if not isinstance(uncertain, list):
            raise ValueError("Invalid uncertain_fields in OCR response.")
        for field in _MEDICINE_FIELDS:
            if field in uncertain:
                medicine[field] = None
            if medicine.get(field) is None and field not in uncertain:
                uncertain.append(field)
    return data


def extract_prescription_ocr(
    image_bytes: bytes,
    filename: str,
) -> PrescriptionOCRResult:
    """Validate an image, request structured OCR from Gemini, and validate its schema.

    The returned OCR result is explicitly unverified. It contains transcription only;
    it does not interpret the prescription or produce medical recommendations.
    """
    mime_type = validate_prescription_image(image_bytes, filename)
    image_data = base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "contents": [{
            "parts": [
                {"text": TRANSCRIPTION_PROMPT},
                {"inline_data": {"mime_type": mime_type, "data": image_data}},
            ]
        }],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = requests.post(
            GEMINI_URL,
            params={"key": GEMINI_API_KEY},
            json=payload,
            timeout=90,
        )
        response.raise_for_status()
        response_data = response.json()
        response_text = response_data["candidates"][0]["content"]["parts"][0]["text"]
        if not isinstance(response_text, str) or not response_text.strip():
            raise PrescriptionServiceError("Gemini returned an empty OCR result.")

        parsed = json.loads(response_text)
        if not isinstance(parsed, dict):
            raise PrescriptionServiceError("Gemini returned an invalid OCR result.")
        parsed = _validate_uncertainty(parsed)
        return PrescriptionOCRResult.model_validate(parsed)

    except requests.exceptions.Timeout as error:
        raise PrescriptionServiceError("Gemini OCR request timed out.") from error
    except requests.exceptions.RequestException as error:
        raise PrescriptionServiceError("Unable to connect to Gemini OCR.") from error
    except (
        AttributeError,
        KeyError,
        IndexError,
        TypeError,
        json.JSONDecodeError,
        ValidationError,
        ValueError,
    ) as error:
        raise PrescriptionServiceError("Gemini returned invalid structured OCR data.") from error


def generate_bangla_prescription_explanation(
    verified_details: PrescriptionVerification,
) -> BanglaPrescriptionExplanation:
    """Explain confirmed prescription wording in simple Bangla, without medical advice."""
    if not isinstance(verified_details, PrescriptionVerification):
        raise ValueError("User-verified prescription details are required.")
    if verified_details.confirmed is not True:
        raise ValueError("Prescription details must be explicitly confirmed.")

    medicine_data = [medicine.model_dump() for medicine in verified_details.medicines]
    uncertain_fields_by_medicine = []
    for index, medicine in enumerate(medicine_data, start=1):
        fields = list(medicine.get("uncertain_fields") or [])
        fields.extend(
            field
            for field in _MEDICINE_FIELDS
            if medicine.get(field) is None and field not in fields
        )
        if fields:
            uncertain_fields_by_medicine.append((index, fields))
    uncertain = bool(uncertain_fields_by_medicine)
    prompt = f"""Explain these user-verified prescription details in simple, clear Bangla.
This is the explanation stage, separate from OCR. The supplied values were reviewed by the user.
Return only a JSON object with this structure:
{{
  "explanation_bangla": "brief explanation in Bangla",
  "medicine_explanations": ["one short explanation per medicine, in the same order"]
}}

Rules:
- Explain only the medicine names and instructions explicitly present in the supplied data.
- Keep every medicine name, brand name, generic name, product name, medical term, and other
  English term exactly as supplied, in English. Never translate, transliterate, respell, or
  phonetically rewrite these terms in Bengali. Explain around the original terms in Bangla.
- Preserve numbers, decimal values, strengths, units, abbreviations, symbols, and dosage
  notation exactly as supplied. Do not translate or expand them.
- Preserve Bangla terms in Bangla. For mixed-language details, retain the original language and
  script of each supplied term while writing the explanation in Bangla.
- Preserve each dosage and instruction exactly as written. You may add a simple Bangla explanation,
  but keep the original instruction unchanged and do not change its meaning.
- Never interpret dosage notation such as 0-1-0 or 1-0-1 as morning, afternoon, or night timing.
- Do not infer a medicine's purpose, use, or benefit. Do not diagnose, recommend a medicine,
  suggest treatment, add dosage/frequency/duration, or infer any missing detail.
- For any null or uncertain field, say that it is unclear; advise the user to confirm it with a
  doctor or pharmacist. Do not fill it in.
- Do not add medical facts about the medicines.
- Keep medicine_explanations in the same order as the supplied medicines.

Confirmed prescription details:
{json.dumps({"medicines": medicine_data, "other_instructions": verified_details.other_instructions}, ensure_ascii=False)}"""
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = requests.post(
            GEMINI_URL,
            params={"key": GEMINI_API_KEY},
            json=payload,
            timeout=90,
        )
        response.raise_for_status()
        response_data = response.json()
        response_text = response_data["candidates"][0]["content"]["parts"][0]["text"]
        if not isinstance(response_text, str) or not response_text.strip():
            raise PrescriptionServiceError("Gemini returned an empty explanation.")

        parsed = json.loads(response_text)
        if not isinstance(parsed, dict):
            raise PrescriptionServiceError("Gemini returned an invalid explanation.")
        explanation = BanglaPrescriptionExplanation.model_validate(parsed)
        if len(explanation.medicine_explanations) != len(medicine_data):
            raise PrescriptionServiceError("Gemini returned an incomplete explanation.")

        # Retain every verified instruction verbatim even if Gemini paraphrases it.
        for index, medicine in enumerate(medicine_data):
            instruction = medicine.get("instructions")
            if instruction and instruction not in explanation.medicine_explanations[index]:
                explanation.medicine_explanations[index] = (
                    f"{explanation.medicine_explanations[index].rstrip()}\n"
                    f"মূল নির্দেশনা: {instruction}"
                )

        if uncertain:
            field_labels = {
                "medicine_name": "medicine name",
                "strength": "strength",
                "instructions": "instructions",
                "duration": "duration",
            }
            missing_details = "; ".join(
                f"medicine {index}: {', '.join(field_labels.get(field, field) for field in fields)}"
                for index, fields in uncertain_fields_by_medicine
            )
            caution = (
                f"কিছু তথ্য স্পষ্ট নয় বা অনিশ্চিত ({missing_details})। "
                "এগুলো নিশ্চিত করতে চিকিৎসক বা ফার্মাসিস্টের সঙ্গে কথা বলুন।"
            )
            if caution not in explanation.explanation_bangla:
                explanation.explanation_bangla = (
                    f"{explanation.explanation_bangla.rstrip()}\n\n{caution}"
                )
        return explanation

    except requests.exceptions.Timeout as error:
        raise PrescriptionServiceError("Gemini explanation request timed out.") from error
    except requests.exceptions.RequestException as error:
        raise PrescriptionServiceError("Unable to connect to Gemini explanation service.") from error
    except (
        AttributeError,
        KeyError,
        IndexError,
        TypeError,
        json.JSONDecodeError,
        ValidationError,
        ValueError,
    ) as error:
        raise PrescriptionServiceError("Gemini returned an invalid explanation response.") from error
