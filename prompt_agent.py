# prompt_agent.py
import os
import re
import json
from dotenv import load_dotenv
from groq import Groq
from cdasws import CdasWs
import pandas as pd

# --- Load environment variables ---
load_dotenv()
groq_api_key = os.getenv("GROQ_API_KEY")
if not groq_api_key:
    raise ValueError("❌ Missing GROQ_API_KEY in .env file")

# --- Initialize Groq client ---
client = Groq(api_key=groq_api_key)

# --- CDAWeb API client ---
cdas = CdasWs()

# --- Load local variable map ---
with open("variable_map.json", "r") as f:
    variable_map = json.load(f)

# --- Load Generic Variable Mapping ---
def load_generic_variable_map():
    """Load the comprehensive generic variable mapping from JSON file."""
    try:
        with open('generic_variable_map.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("⚠️ Warning: generic_variable_map.json not found. Using fallback mapping.")
        # Fallback mapping for basic cases
        return {
            'B_GSE': {
                'MMS1': {'FGM': [{'full_name': 'mms1_fgm_b_gse_srvy_l2', 'dataset': 'MMS1_FGM_SRVY_L2'}]},
                'MMS2': {'FGM': [{'full_name': 'mms2_fgm_b_gse_srvy_l2', 'dataset': 'MMS2_FGM_SRVY_L2'}]}
            }
        }
    except Exception as e:
        print(f"⚠️ Warning: Error loading generic variable map: {e}. Using fallback mapping.")
        return {}

generic_var_map = load_generic_variable_map()

def map_generic_variables(generic_vars, spacecrafts, instrument):
    """Map generic variable names to full CDAWeb variable names for specific spacecrafts and instrument."""
    mapped_vars = {}
    
    for sc in spacecrafts:
        sc_upper = sc.upper()  # Convert to uppercase to match the map
        mapped_vars[sc] = []
        
        for generic_var in generic_vars:
            if generic_var in generic_var_map:
                if sc_upper in generic_var_map[generic_var]:
                    if instrument.upper() in generic_var_map[generic_var][sc_upper]:
                        # Get the first available variable for this combination
                        var_info = generic_var_map[generic_var][sc_upper][instrument.upper()][0]
                        mapped_vars[sc].append(var_info['full_name'])
                    else:
                        print(f"⚠️ No {generic_var} variables found for {sc} {instrument}")
                else:
                    print(f"⚠️ No {generic_var} variables found for {sc}")
            else:
                print(f"⚠️ Unknown generic variable: {generic_var}")
    
    return mapped_vars

# --- Strict JSON schema ---
JSON_SCHEMA = {
    "spacecraft": ["Array of spacecraft IDs like mms1, mms2"],
    "instrument": "Instrument name, e.g., fgm, scm",
    "level": "Data level, e.g., SRVY_L2",
    "variables": "Optional: list of exact variable names",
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

# --- Validate parameters ---
def validate_params(data):
    required = ["spacecraft", "instrument", "level", "start_time", "end_time"]
    if not data:
        return False
    return all(key in data and data[key] for key in required)

# --- Interpret user prompt ---
def interpret_query(user_prompt):
    system_prompt = f"""
You are a CDAWeb data extraction assistant. Extract ALL required parameters
to fetch data using CDAWeb.

STRICTLY return JSON in this schema:

{json.dumps(JSON_SCHEMA, indent=2)}

Rules:
- spacecraft: array of spacecraft IDs like ["mms1","mms2"]
- instrument: instrument name like "fgm" or "scm"
- level: data level like "SRVY_L2"
- variables: optional list of full CDAWeb variable names
- start_time and end_time must be in ISO8601 UTC
- Do not add extra text
    """
    for attempt in range(2):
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
    raise ValueError(f"❌ Could not extract valid parameters.\nRaw output:\n{raw_output}")

# --- Construct dataset key ---
def get_dataset_key(spacecraft, instrument, level):
    return f"{spacecraft.upper()}_{instrument.upper()}_{level.upper()}"

# --- Ask user to select variables by index ---
def select_variables(params):
    # Ensure variables is always a list
    if "variables" in params and isinstance(params["variables"], str):
        params["variables"] = [params["variables"]]
    
    # Check if variables are generic (need mapping)
    generic_vars = []
    specific_vars = []
    
    if params.get("variables"):
        for var in params["variables"]:
            if var in generic_var_map:
                generic_vars.append(var)
            else:
                specific_vars.append(var)
    
    # If we have generic variables, map them first
    if generic_vars:
        print(f"🔍 Mapping generic variables: {generic_vars}")
        mapped_vars = map_generic_variables(generic_vars, params["spacecraft"], params["instrument"])
        
        # Update params with mapped variables
        for sc in params["spacecraft"]:
            if sc in mapped_vars and mapped_vars[sc]:
                params["variables"] = mapped_vars[sc]
                print(f"✅ Mapped variables for {sc}: {mapped_vars[sc]}")
            else:
                print(f"⚠️ No variables mapped for {sc}, skipping")
                continue
    
    # Process each spacecraft
    for sc in params["spacecraft"]:
        dataset_key = get_dataset_key(sc, params["instrument"], params["level"])
        available_vars = variable_map.get(dataset_key, [])
        
        if not available_vars:
            print(f"⚠ No variables found for {dataset_key}, skipping {sc}")
            continue

        # If variables not provided or empty, ask user
        if not params.get("variables"):
            print(f"\nSelect variables for {sc} ({dataset_key}):")
            for i, v in enumerate(available_vars, 1):
                print(f" {i}. {v}")
            
            try:
                choice = input(f"Enter variable numbers (comma-separated) for {sc}: ").strip()
                if choice:
                    indices = [int(x.strip()) - 1 for x in choice.split(",")]
                    params["variables"] = [available_vars[i] for i in indices if 0 <= i < len(available_vars)]
                else:
                    print(f"⚠ No variables selected for {sc}, skipping")
                    continue
            except (ValueError, IndexError):
                print(f"⚠ Invalid selection for {sc}, skipping")
                continue

        # Filter variables to only include available ones
        if params.get("variables"):
            available_vars_set = set(available_vars)
            filtered_vars = [v for v in params["variables"] if v in available_vars_set]
            
            if not filtered_vars:
                print(f"⚠ No requested variables available for {sc} ({dataset_key})")
                print(f"Available: {available_vars[:5]}{'...' if len(available_vars) > 5 else ''}")
                continue
            
            if len(filtered_vars) != len(params["variables"]):
                missing = set(params["variables"]) - set(available_vars)
                print(f"⚠ Some variables not available for {sc}: {missing}")
            
            params["variables"] = filtered_vars
            print(f"✅ Using variables for {sc}: {params['variables']}")

        # Fetch data for this spacecraft
        try:
            fetch_cdaweb_data(sc, params["instrument"], params["level"], params["variables"], 
                            params["start_time"], params["end_time"], params["output_path"])
        except Exception as e:
            print(f"❌ Error fetching data for {sc}: {e}")
            continue

# --- Fetch data per spacecraft and save CSV ---
def fetch_multi_spacecraft(params, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    for sc, vars_list in params.get("variables_map", {}).items():
        if not vars_list:
            print(f"⚠ No variables for {sc}, skipping")
            continue
        dataset_id = get_dataset_key(sc, params["instrument"], params["level"])
        print(f"\n📡 Fetching {dataset_id} with variables {vars_list}")
        try:
            meta, data = cdas.get_data(dataset_id, vars_list, params["start_time"], params["end_time"])
        except Exception as e:
            print(f"⚠ Error fetching data for {sc}: {e}")
            continue

        if not data or "Epoch" not in data:
            print(f"⚠ No data returned for {sc}")
            continue

        df = pd.DataFrame({"Time": data["Epoch"]})
        for var in vars_list:
            arr = data[var]
            if hasattr(arr, "ndim") and arr.ndim == 2:
                cols = [f"{var}_{i+1}" for i in range(arr.shape[1])]
                df = pd.concat([df, pd.DataFrame(arr, columns=cols)], axis=1)
            else:
                df[var] = arr

        output_path = os.path.join(output_dir, f"{dataset_id}.csv")
        df.to_csv(output_path, index=False)
        print(f"✅ Saved {output_path}")

# --- Run ---
if __name__ == "__main__":
    user_prompt = input("Enter your data request: ")
    params = interpret_query(user_prompt)
    print("✅ Extracted parameters:", json.dumps(params, indent=2))

    # Ask user to select variables if missing
    params = select_variables(params)

    # Fetch data and save
    fetch_multi_spacecraft(params, "data_output")
