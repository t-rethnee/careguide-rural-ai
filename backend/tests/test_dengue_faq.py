import requests
import json

# Test the FAQ endpoint (no auth required)
questions = [
    "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09bf \u0996\u09be\u09a6\u09be \u0989\u099a\u09bf\u09a4?",
    "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09cb\u09a8 \u09b2\u0995\u09cd\u09b7\u09be \u09a6\u09c7\u0996\u09be \u09b8\u09c7 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09af\u09be\u09ac?",
    "\u09a1\u09c7\u0982\u0997\u09c1 \u099c\u09ac\u09b0",
]

for q in questions:
    print("\n=== Testing FAQ ===")
    resp = requests.post('http://localhost:8000/api/assistant/faq', 
        json={'question': q})
    print(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        print(f"Answer length: {len(data.get('answer', ''))}")
        print(f"Sources count: {len(data.get('sources', []))}")
        print(f"Answer preview: {data.get('answer', '')[:300]}")
    else:
        print(f"Error: {resp.text}")