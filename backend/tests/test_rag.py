
from ai_service import generate_healthcare_response


# =====================================
# CareGuide RAG Integration Test
# =====================================

def main():

    print("======================================")
    print("CareGuide - RAG Integration Test")
    print("======================================")

    question = input(
        "\nEnter your healthcare question: "
    ).strip()

    if not question:
        print("Please enter a healthcare question.")
        return

    print("\nGenerating healthcare response...")

    try:

        answer = generate_healthcare_response(question)

        print("\n========== CAREGUIDE AI RESPONSE ==========")
        print(answer)
        print("\n============================================")

    except Exception as error:

        print("\nRAG response generation failed!")
        print("Error:", str(error))


if __name__ == "__main__":
    main()
