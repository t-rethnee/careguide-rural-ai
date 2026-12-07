print("Test started...")

from ai_service import generate_healthcare_response

print("Gemini service imported successfully...")

question = "জ্বর হলে সাধারণত কী কী যত্ন নেওয়া উচিত?"

print("Sending request to Gemini...")

answer = generate_healthcare_response(question)

print("\nGemini Response:")
print(answer)

print("\nTest completed!")