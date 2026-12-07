import sys
sys.path.insert(0, '.')

# Test the lower() behavior
q = "\u09a1\u09c7\u0982\u0997\u09c1 \u099c\u09ac\u09b0"  # ডেঙ্গু জ্বর
term1 = "\u09a1\u09c7\u0982\u0997\u09c1"  # ডেঙ্গু
term2 = "\u09a1\u09c7\u0982\u0997\u09c1 \u099c\u09ac\u09b0"  # ডেঙ্গু জ্বর

output = []
output.append("Original: " + repr(q))
output.append("Lower: " + repr(q.lower()))
output.append("term1 in q: " + str(term1 in q))
output.append("term1 in q.lower(): " + str(term1 in q.lower()))
output.append("term2 in q: " + str(term2 in q))
output.append("term2 in q.lower(): " + str(term2 in q.lower()))

with open("lower_output.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(output))

print("Done - check lower_output.txt")