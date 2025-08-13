import json
from prompt_agent import interpret_query

print("🚀 Testing AI Agent for CDAWeb parameter extraction...\n")

# Example test prompt
prompt = "Get magnetic and electric field data from MMS1, MMS2, MMS3, and MMS4 between 2017-07-17 15:00 and 2017-07-17 15:10"

raw_output = interpret_query(prompt)

print("\n=== Raw Model Output ===")
print(raw_output)

# ✅ If output is already a dict, no need to load again
if isinstance(raw_output, str):
    try:
        parsed = json.loads(raw_output)
    except json.JSONDecodeError:
        print("❌ Could not parse JSON from string output.")
        parsed = {}
elif isinstance(raw_output, dict):
    parsed = raw_output
else:
    print("❌ Unexpected output type:", type(raw_output))
    parsed = {}

print("\n=== Parsed JSON ===")
print(json.dumps(parsed, indent=2))
