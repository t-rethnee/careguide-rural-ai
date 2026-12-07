"""Manually transcribe a prescription image with the configured Gemini model."""

import base64
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv


MODEL_NAME = "gemini-3.5-flash-lite"
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/"
    f"v1beta/models/{MODEL_NAME}:generateContent"
)
SUPPORTED_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
TRANSCRIPTION_PROMPT = """Read this prescription and return only a valid JSON object matching this exact structure:
{
  "prescription_text": "Complete extracted text",
  "medicines": [
    {
      "medicine_name": "Exact visible name or null",
      "strength": "Exact visible strength or null",
      "instructions": "Exact visible instructions or null",
      "duration": "Exact visible duration or null",
      "uncertain_fields": []
    }
  ],
  "other_instructions": [],
  "unreadable_text": []
}

Transcribe both Bengali and English handwriting. Preserve original wording, spelling, language, and line order; keep Bengali in Bengali script. Do not interpret, correct, translate, or recommend medicines.
Never guess or infer medicine names, strengths, instructions, dosage, frequency, or duration. Use null for any medicine field that is not visible and confidently readable. For each medicine, list the names of fields set to null or otherwise uncertain in uncertain_fields (for example: "strength"). Put unreadable portions in unreadable_text, using [UNCLEAR] where appropriate. Keep prescription_text as a faithful transcription and do not add explanations or commentary.
Use JSON null (not the string "null") for unknown medicine fields. Use arrays for medicines, other_instructions, uncertain_fields, and unreadable_text. Do not wrap the JSON in Markdown fences."""


def main() -> int:
    load_dotenv(Path(__file__).with_name(".env"))
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        print("Error: GEMINI_API_KEY is missing from backend/.env.", file=sys.stderr)
        return 1

    image_path_text = input("Prescription image path: ").strip().strip('"')
    if not image_path_text:
        print("Error: No image path was provided.", file=sys.stderr)
        return 1

    image_path = Path(image_path_text).expanduser()
    if not image_path.is_file():
        print("Error: Image path does not point to a readable file.", file=sys.stderr)
        return 1

    mime_type = SUPPORTED_MIME_TYPES.get(image_path.suffix.lower())
    if not mime_type:
        print("Error: Supported formats are JPG, JPEG, PNG, and WEBP.", file=sys.stderr)
        return 1

    try:
        image_data = base64.b64encode(image_path.read_bytes()).decode("ascii")
    except OSError:
        print("Error: Could not read the image file.", file=sys.stderr)
        return 1

    payload = {
        "contents": [
            {
                "parts": [
                    {"text": TRANSCRIPTION_PROMPT},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": image_data,
                        }
                    },
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "responseMimeType": "application/json",
        },
    }

    try:
        response = requests.post(
            GEMINI_URL,
            params={"key": api_key},
            json=payload,
            timeout=90,
        )
        response.raise_for_status()
        data = response.json()
        response_text = data["candidates"][0]["content"]["parts"][0]["text"]
        if not isinstance(response_text, str) or not response_text.strip():
            print("Error: Gemini returned no structured result.", file=sys.stderr)
            return 1
        result = json.loads(response_text)
        if (
            not isinstance(result, dict)
            or not isinstance(result.get("prescription_text"), str)
            or not isinstance(result.get("medicines"), list)
            or not isinstance(result.get("other_instructions"), list)
            or not isinstance(result.get("unreadable_text"), list)
        ):
            print("Error: Gemini returned JSON with an invalid structure.", file=sys.stderr)
            return 1
        for medicine in result["medicines"]:
            if (
                not isinstance(medicine, dict)
                or not isinstance(medicine.get("uncertain_fields"), list)
                or any(
                    medicine.get(field) is not None
                    and not isinstance(medicine.get(field), str)
                    for field in ("medicine_name", "strength", "instructions", "duration")
                )
            ):
                print("Error: Gemini returned a medicine entry with an invalid structure.", file=sys.stderr)
                return 1
    except requests.exceptions.Timeout:
        print("Error: Gemini API request timed out.", file=sys.stderr)
        return 1
    except requests.exceptions.RequestException:
        print("Error: Gemini API request failed.", file=sys.stderr)
        return 1
    except json.JSONDecodeError:
        print("Error: Gemini returned invalid JSON.", file=sys.stderr)
        return 1
    except (KeyError, IndexError, TypeError, ValueError):
        print("Error: Gemini returned an invalid response.", file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
