import os
import requests
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")

url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"

payload = {
    "contents": [
        {
            "parts": [
                {"text": "বাংলায় এক বাক্যে বলো, পানি পান করা কেন জরুরি?"}
            ]
        }
    ],
    "generationConfig": {
        "maxOutputTokens": 100
    }
}

print("Testing Gemini Flash Lite...")

try:
    response = requests.post(
        url,
        params={"key": api_key},
        json=payload,
        timeout=90
    )

    print("HTTP Status:", response.status_code)

    if response.status_code == 200:
        data = response.json()
        print("\nGemini Response:")
        print(data["candidates"][0]["content"]["parts"][0]["text"])
    else:
        print("API Error:")
        print(response.text[:2000])

except requests.exceptions.Timeout:
    print("Request timed out after 90 seconds.")

except requests.exceptions.RequestException as e:
    print("Connection error:", str(e))