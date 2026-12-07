
from embedding_service import generate_embedding

question = "আমার তিন দিন ধরে জ্বর। এখন আমার কী করা উচিত?"

print("\nGenerating embedding...\n")

embedding = generate_embedding(question)

print("Embedding generated successfully!")
print("Embedding dimensions:", len(embedding))
print("First 5 values:", embedding[:5])
