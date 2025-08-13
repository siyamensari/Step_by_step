# prompt_agent.py
import os
import re
import json
from dotenv import load_dotenv
from groq import Groq

# --- Load environment variables ---
load_dotenv()
groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    raise ValueError("❌ Missing GROQ_API_KEY in .env file")

# --- Initialize Groq client ---
client = Groq(api_key=groq_api_key)

# --- Strict JSON schema for CDAWeb ---
JSON_SCHEMA = {
    "dataset_id": "Exact CDAWeb dataset name (string)",
    "variables": ["Exact CDAWeb variable names (array of strings)"],
    "spacecraft": ["Spacecraft IDs like mms1, mms2, etc. (array of strings)"],
    "start_time": "ISO8601 UTC start time, e.g. 2017-07-17T15:00:00Z",
    "end_time": "ISO8601 UTC end time, e.g. 2017-07-17T15:10:00Z"
}

# --- Helper: Extract clean JSON from LLM output ---
def extract_json(text):
    match = re.search(r"\{[\s\S]*\}", text)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None

# --- Helper: Validate CDAWeb parameters ---
def validate_params(data):
    required = ["dataset_id", "variables", "spacecraft", "start_time", "end_time"]
    if not data:
        return False
    return all(key in data and data[key] for key in required)

# --- Main function: Interpret query ---
def interpret_query(user_prompt):
    system_prompt = f"""
You are a CDAWeb data extraction agent. Extract ALL parameters needed for a valid cdasws API call.

STRICTLY return ONLY JSON in this exact schema, no extra text:

{json.dumps(JSON_SCHEMA, indent=2)}

Rules:
- dataset_id must match exact CDAWeb dataset name.
- variables must be full variable IDs from CDAWeb (not shortened).
- spacecraft must be an array of strings like ["mms1", "mms2"].
- start_time and end_time must be in ISO8601 UTC format (YYYY-MM-DDTHH:MM:SSZ).
- Do not explain or add extra text.
    """

    for attempt in range(2):  # retry up to 2 times
        completion = client.chat.completions.create(
            model="llama3-70b-8192",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0
        )

        raw_output = completion.choices[0].message.content.strip()
        parsed = extract_json(raw_output)

        if validate_params(parsed):
            return parsed

    raise ValueError(f"❌ Could not extract valid CDAWeb parameters from prompt.\nRaw output:\n{raw_output}")


if __name__ == "__main__":
    test_prompt = "Get magnetic field data (Bx, By, Bz) from MMS1 and MMS2 on 2017-07-17 from 15:00 to 15:10 UTC in survey mode."
    result = interpret_query(test_prompt)
    print("✅ Extracted parameters:", json.dumps(result, indent=2))
