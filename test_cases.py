from main import app

test_cases = [
    {
        "name": "Wrong key",
        "key_pressed": "7",
        "transcript": "",
        "expected": "invalid_key"
    },
    {
        "name": "No answer",
        "key_pressed": None,
        "transcript": "",
        "expected": "no_answer"
    },
    {
        "name": "Customer unavailable after confirmation",
        "key_pressed": "1",
        "transcript": "I pressed 1, but I will not be home tomorrow.",
        "expected": "reschedule"
    },
    {
        "name": "Vague preferred time",
        "key_pressed": "3",
        "transcript": "After lunch maybe, I am not sure.",
        "expected": "human"
    },
    {
        "name": "Requested slot is full",
        "key_pressed": "3",
        "transcript": "I want the 9-11 AM slot.",
        "expected": "human"
    },
    {
        "name": "Burning smell",
        "key_pressed": "1",
        "transcript": "My washing machine has a burning smell.",
        "expected": "human"
    },
    {
        "name": "Unknown repair cost",
        "key_pressed": "1",
        "transcript": "How much will it cost to repair my refrigerator?",
        "expected": "human"
    },
    {
        "name": "Do not call again",
        "key_pressed": "1",
        "transcript": "Please do not call me again.",
        "expected": "opt_out"
    }
]

passed = 0

print("\n========== VOICE AI AGENT TESTING ==========\n")

for i, test in enumerate(test_cases, start=1):

    result = app.invoke({
        "customer_name": f"Test Customer {i}",
        "key_pressed": test["key_pressed"],
        "transcript": test["transcript"]
    })

    actual = result.get("status")
    expected = test["expected"]

    if actual == expected:
        status = "PASS"
        passed += 1
    else:
        status = "FAIL"

    print(f"Test {i}: {test['name']}")
    print(f"Expected: {expected}")
    print(f"Actual:   {actual}")
    print(f"Result:   {status}")
    print("-" * 45)

print("\n========== FINAL SUMMARY ==========")
print(f"Total tests: {len(test_cases)}")
print(f"Passed: {passed}")
print(f"Failed: {len(test_cases) - passed}")
print(f"Accuracy: {passed / len(test_cases) * 100:.2f}%")