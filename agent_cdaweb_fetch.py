# agent_cdaweb_fetch.py
import json
from datetime import datetime
from prompt_agent import run_agent  # your Groq agent wrapper
from cdaweb_fetch import fetch_cdaweb_data, parse_time

print("🚀 Testing AI Agent → CDAWeb API Fetch...\n")

# Step 1: Ask the user for a natural-language query
query = input("Enter your CDAWeb request: ").strip()

# Step 2: Run the AI agent to extract parameters
raw_output = run_agent(query)

# Ensure the agent output is a dict
if isinstance(raw_output, str):
    try:
        parsed = json.loads(raw_output)
    except json.JSONDecodeError as e:
        print(f"❌ Failed to parse JSON from agent: {e}")
        print("Raw output:", raw_output)
        exit(1)
elif isinstance(raw_output, dict):
    parsed = raw_output
else:
    print(f"❌ Unexpected output type from agent: {type(raw_output)}")
    print(raw_output)
    exit(1)

print("\n=== Parsed Parameters ===")
print(json.dumps(parsed, indent=2))

# Step 3: Extract parameters for API call
dataset_id = parsed.get("dataset_id")
variables = parsed.get("variables", [])
start_time_str = parsed.get("start_time")
end_time_str = parsed.get("end_time")

if not all([dataset_id, variables, start_time_str, end_time_str]):
    print("❌ Missing one or more required parameters.")
    exit(1)

start_time = parse_time(start_time_str)
end_time = parse_time(end_time_str)

# Step 4: Fetch data from CDAWeb
df, ds, meta = fetch_cdaweb_data(dataset_id, variables, start_time, end_time)

print("\n--- DataFrame preview ---")
print(df.head())

print("\n--- Xarray dataset preview ---")
print(ds)

print("\n--- Metadata ---")
for var, info in meta.items():
    print(f"{var}: {info}")
