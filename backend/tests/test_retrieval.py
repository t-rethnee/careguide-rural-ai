import sys
sys.path.insert(0, '.')

from retrieval_service import search_relevant_documents, _expand_bengali_query

# Bengali queries with proper unicode escapes
q1 = "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09bf \u0996\u09be\u09a6\u09be \u0989\u099a\u09bf\u09a4?"  # ডেঙ্গু হলে কী খাওয়া উচিত?
q2 = "\u09a1\u09c7\u0982\u0997\u09c1 \u09b9\u09be\u09b2\u09c7 \u0995\u09cb\u09a8 \u09b2\u0995\u09cd\u09b7\u09be \u09a6\u09c7\u0995\u09be \u09b8\u09c7 \u09b9\u09be\u09b8\u09aa\u09be\u09a4\u09be\u09b2\u09c7 \u09af\u09be\u09ac?"  # ডেঙ্গু হলে কোন লক্ষণ দেখা দিলে হাসপাতালে যাব?
q3 = "\u09a1\u09c7\u0982\u0997\u09c1 \u099c\u09ac\u09b0"  # ডেঙ্গু জ্বর

questions = [q1, q2, q3]

output = []
for q in questions:
    output.append(f"\n=== Original: {repr(q)} ===")
    expanded = _expand_bengali_query(q)
    output.append(f"Expanded: {repr(expanded[:200])}...")
    
    results = search_relevant_documents(q, top_k=5)
    output.append(f"Results count: {len(results)}")
    for i, r in enumerate(results):
        output.append(f"  Result {i+1}: score={r['similarity_score']:.4f}, source={r['source_title']}, page={r['page_number']}")

with open("retrieval_output.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output))

print("Done - check retrieval_output.txt")