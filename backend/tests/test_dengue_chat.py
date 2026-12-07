import requests
import json
import sys

# Use the generated token
token = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZXhwIjoxNzk2NTkzNjc1fQ.RvXvfbgSkmYffL_qn_QjqYajx0FmMFG2HOo70zWK7XE"
headers = {'Authorization': f'Bearer {token}'}

# Test the failing queries
questions = [
    "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09bf \u0996\u09be\u09a6\u09be \u0989\u099a\u09bf\u09a4?",
    "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09cb\u09a8 \u09b2\u0995\u09cd\u09b7\u09be \u09a6\u09c7\u0995\u09be \u09b8\u09c7 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09af\u09be\u09ac?",
    "\u09a1\u09c7\u0982\u0997\u09c1 \u099c\u09ac\u09b0",
]

output = []
for q in questions:
    output.append("\n=== Testing ===")
    resp = requests.post('http://localhost:8000/api/assistant/chat', 
        json={'question': q}, headers=headers)
    output.append(f"Status: {resp.status_code}")
    if resp.status_code == 200:
        data = resp.json()
        answer = data.get('answer', '')
        output.append(f"Answer length: {len(answer)}")
        output.append(f"Facilities count: {len(data.get('facilities', []))}")
        # Use repr to safely display
        output.append(f"Answer preview (repr): {repr(answer[:300])}")
    else:
        output.append(f"Error: {resp.text}")

# Write to file
with open("test_output.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output))

print("Done - check test_output.txt")