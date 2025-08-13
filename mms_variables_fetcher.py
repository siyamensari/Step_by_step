import json
from cdasws import CdasWs

def get_dataset_id(d):
    for key in ['Id', 'id', 'ID']:
        val = d.get(key)
        if isinstance(val, str):
            return val
    return ''

def get_mms_dataset_ids():
    cdas = CdasWs()
    print("Fetching all datasets from CDAWeb...")
    all_datasets = cdas.get_datasets()

    mms_satellites = ['mms1', 'mms2', 'mms3', 'mms4']
    mms_ids = set()

    for d in all_datasets:
        did = get_dataset_id(d)
        if not did:
            continue
        did_lower = did.lower()
        if any(sat in did_lower for sat in mms_satellites):
            mms_ids.add(did)

    mms_ids = sorted(mms_ids)
    print(f"Found {len(mms_ids)} MMS datasets.")
    return mms_ids

def get_variables_for_datasets(dataset_ids):
    cdas = CdasWs()
    dataset_vars = {}

    for dsid in dataset_ids:
        try:
            print(f"Fetching variables for dataset {dsid} ...")
            vars_info = cdas.get_variables(dsid)
            var_list = []
            for v in vars_info:
                # Safely extract fields with fallback defaults
                var_obj = {
                    "Name": v.get("Variable") or v.get("Name") or "",
                    "ShortDescription": v.get("ShortDescription") or "",
                    "LongDescription": v.get("LongDescription") or "",
                    "Units": v.get("Units") or v.get("Unit") or "",
                    "DataType": v.get("DataType") or v.get("Type") or "",
                    "FillValue": v.get("Fill_Value") or v.get("FillValue") or None,
                }
                # Clean variable name
                var_obj["Name"] = var_obj["Name"].strip()
                if var_obj["Name"]:
                    var_list.append(var_obj)
            dataset_vars[dsid] = var_list
        except Exception as e:
            print(f"Error fetching variables for {dsid}: {e}")
            dataset_vars[dsid] = []

    return dataset_vars

def save_json(data, filename):
    try:
        with open(filename, 'w') as f:
            json.dump(data, f, indent=2)
        print(f"Saved JSON file: {filename}")
    except Exception as e:
        print(f"Failed to save JSON file {filename}: {e}")

def build_summarized_view(full_map):
    summarized = {}
    for dsid, vars_list in full_map.items():
        summarized[dsid] = []
        for v in vars_list:
            summarized[dsid].append({
                "Name": v["Name"],
                "ShortDescription": v.get("ShortDescription", "")
            })
    return summarized

def lookup_variable(json_map, keyword):
    keyword = keyword.lower()
    results = []
    for dsid, vars_list in json_map.items():
        for v in vars_list:
            if keyword in v["Name"].lower() or keyword in v.get("ShortDescription", "").lower():
                results.append({
                    "Dataset": dsid,
                    "Name": v["Name"],
                    "ShortDescription": v.get("ShortDescription", ""),
                    "LongDescription": v.get("LongDescription", "")
                })
    return results

def main():
    mms_dataset_ids = get_mms_dataset_ids()
    if not mms_dataset_ids:
        print("No MMS datasets found. Exiting.")
        return

    full_map = get_variables_for_datasets(mms_dataset_ids)
    save_json(full_map, "mms_datasets_variables_detailed.json")

    summarized_map = build_summarized_view(full_map)
    save_json(summarized_map, "mms_datasets_variables_summary.json")

    # Example lookup usage
    example_keyword = "magnetic"
    print(f"\nLookup results for keyword '{example_keyword}':")
    matches = lookup_variable(full_map, example_keyword)
    for m in matches[:10]:  # Show first 10 matches
        print(f"{m['Dataset']} - {m['Name']}: {m['ShortDescription']}")

if __name__ == "__main__":
    main()
