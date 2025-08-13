import json
from typing import List, Dict, Optional

class VariableLookup:
    def __init__(self, json_path: str):
        with open(json_path, 'r') as f:
            self.data = json.load(f)  # { dataset_id: [variable metadata dicts] }

        # Build reverse index: variable name → dataset_id
        self.var_to_dataset = {}
        for dsid, vars_list in self.data.items():
            for var in vars_list:
                name = var.get("Name", "").lower()
                if name:
                    self.var_to_dataset[name] = dsid

    def list_datasets(self) -> List[str]:
        """Return a list of dataset IDs."""
        return list(self.data.keys())

    def list_variables(self, dataset_id: str) -> List[str]:
        """Return variable names for a given dataset ID."""
        vars_list = self.data.get(dataset_id, [])
        return [var.get("Name", "") for var in vars_list if var.get("Name")]

    def get_variable_metadata(self, dataset_id: str, variable_name: str) -> Optional[Dict]:
        """Return metadata dict for a specific variable in a dataset."""
        vars_list = self.data.get(dataset_id, [])
        variable_name_lower = variable_name.lower()
        for var in vars_list:
            if var.get("Name", "").lower() == variable_name_lower:
                return var
        return None

    def search_variables(self, keyword: str) -> Dict[str, List[Dict]]:
        """
        Search for variables across all datasets by keyword in Name or Description fields.
        Returns dict: { dataset_id: [matched variable metadata dicts] }
        """
        keyword_lower = keyword.lower()
        results = {}
        for dsid, vars_list in self.data.items():
            matched_vars = []
            for var in vars_list:
                name = var.get("Name", "").lower()
                short_desc = var.get("ShortDescription", "").lower()
                long_desc = var.get("LongDescription", "").lower()
                if (keyword_lower in name or
                    keyword_lower in short_desc or
                    keyword_lower in long_desc):
                    matched_vars.append(var)
            if matched_vars:
                results[dsid] = matched_vars
        return results

    def find_dataset_by_variable(self, variable_name: str) -> Optional[str]:
        """Return dataset ID for a given variable name, or None if not found."""
        return self.var_to_dataset.get(variable_name.lower())

# Example usage:
if __name__ == "__main__":
    lookup = VariableLookup("mms_datasets_variables.json")

    print("Datasets:", lookup.list_datasets()[:5])  # Show first 5 datasets
    dsid = lookup.list_datasets()[0]
    print(f"Variables in {dsid}:", lookup.list_variables(dsid)[:5])  # First 5 variables

    search_res = lookup.search_variables("magnetic")
    print(f"Datasets with variables matching 'magnetic': {list(search_res.keys())}")

    var_meta = lookup.get_variable_metadata(dsid, lookup.list_variables(dsid)[0])
    print(f"Metadata for first variable in {dsid}:\n", var_meta)
