# cdaweb_fetch.py
from datetime import datetime, timezone
import pandas as pd
import xarray as xr
from cdasws import CdasWs
import socket
import requests
import sys

# Prefer IPv4
socket.setdefaulttimeout(60)  # global timeout for sockets
orig_getaddrinfo = socket.getaddrinfo


def getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    return orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)


socket.getaddrinfo = getaddrinfo_ipv4

# Connectivity test
try:
    resp = requests.get("https://cdaweb.gsfc.nasa.gov", timeout=30)
    print(f"Connectivity test to cdaweb.gsfc.nasa.gov: {resp.status_code}")
except Exception as e:
    print(f"Failed to connect to cdaweb.gsfc.nasa.gov: {e}")
    sys.exit(1)

cdas = CdasWs(timeout=60)


def parse_time(tstr):
    """Parse ISO8601 time string ending with Z (UTC)."""
    try:
        if tstr.endswith("Z"):
            return datetime.strptime(tstr, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        else:
            raise ValueError("Time must end with 'Z' (UTC). Example: 2017-07-17T15:00:00Z")
    except Exception as e:
        print(f"Invalid time format: {e}")
        sys.exit(1)


def list_datasets(keyword=None):
    """List datasets, optionally filtered by keyword."""
    print("Fetching dataset list...")
    datasets = cdas.get_datasets()
    if keyword:
        keyword = keyword.lower()
        filtered = []
        for d in datasets:
            did = d.get('Id', '')
            dname = d.get('Label', '')
            # Ensure both are strings before calling lower()
            did = did if isinstance(did, str) else ''
            dname = dname if isinstance(dname, str) else ''
            if keyword in did.lower() or keyword in dname.lower():
                filtered.append(d)
        datasets = filtered

    print(f"Found {len(datasets)} datasets matching '{keyword}'" if keyword else f"Found {len(datasets)} datasets:")
    for d in datasets:
        did = d.get('Id', '(no id)')
        dname = d.get('Label', '(no name)')
        print(f"{did}: {dname}")
    print()
    return datasets




def list_variables(dataset_id):
    """List variables for a dataset."""
    print(f"Fetching variables for dataset '{dataset_id}'...")
    try:
        vars_info = cdas.get_variables(dataset_id)
    except Exception as e:
        print(f"Failed to get variables for {dataset_id}: {e}")
        return None
    if not vars_info:
        print("No variables found.")
        return None

    print(f"Variables in {dataset_id}:")

    for v in vars_info:
        # Show keys to debug what fields exist
        # print(v.keys())

        # Attempt to get variable name from common keys
        var_name = None
        for key in ['name', 'Name', 'Variable', 'variable', 'param', 'id']:
            if key in v:
                var_name = v[key]
                break
        if var_name is None:
            var_name = "(unknown)"

        var_desc = v.get('description', v.get('desc', v.get('long_name', 'No description')))
        print(f" - {var_name} ({var_desc})")

    print()
    return vars_info



def fetch_cdaweb_data(dataset_id: str, variables: list, start_time, end_time):
    """
    Fetch CDAWeb data from dataset_id for given variables and time range.
    Preserves vector structure in xarray dataset.
    """
    print(f"Fetching data from {dataset_id} for variables {variables} between {start_time} and {end_time}...")
    try:
        meta, data = cdas.get_data(dataset_id, variables, start_time, end_time)
    except Exception as e:
        print(f"Data fetch error: {e}")
        sys.exit(1)

    df = pd.DataFrame()
    if "Epoch" in data:
        df["Epoch"] = pd.to_datetime(data["Epoch"])
    for var in variables:
        arr = data.get(var)
        if arr is not None:
            # Store vectors as lists or scalars accordingly
            df[var] = list(arr) if hasattr(arr, "__len__") and not isinstance(arr, str) else arr

    ds_vars = {}
    for var in variables:
        arr = data.get(var)
        if arr is not None:
            if hasattr(arr, "shape") and len(arr.shape) == 2:
                ds_vars[var] = (["time", "component"], arr)
            else:
                ds_vars[var] = (["time"], arr)

    coords = {"time": pd.to_datetime(data["Epoch"])} if "Epoch" in data else {}
    ds = xr.Dataset(ds_vars, coords=coords)

    return df, ds, meta


def main():
    print("=== CDAWeb Data Fetch Tool ===\n")
    print("Options:")
    print(" 1. Search datasets by keyword")
    print(" 2. List variables for a dataset")
    print(" 3. Fetch data")
    choice = input("Choose an option (1/2/3): ").strip()

    if choice == "1":
        kw = input("Enter keyword to search datasets: ").strip()
        list_datasets(kw)
        sys.exit(0)

    elif choice == "2":
        ds_id = input("Enter dataset ID to list variables: ").strip()
        list_variables(ds_id)
        sys.exit(0)

    elif choice == "3":
        dataset = input("Enter dataset ID: ").strip()
        # List variables for help
        show_vars = input("Show variables for this dataset before input? (y/n): ").strip().lower()
        if show_vars == 'y':
            list_variables(dataset)

        vars_raw = input("Enter variables (comma-separated): ").strip()
        variables = [v.strip() for v in vars_raw.split(",") if v.strip()]

        start_time_str = input("Enter start time (ISO8601, e.g., 2017-07-17T15:00:00Z): ").strip()
        end_time_str = input("Enter end time (ISO8601, e.g., 2017-07-17T15:15:00Z): ").strip()

        save_formats_raw = input("Save formats? (csv, netcdf, or leave blank): ").strip().lower()
        save_formats = [sf.strip() for sf in save_formats_raw.split(",") if sf.strip()]

        out_base = input("Enter output file base name (without extension, leave blank to skip save): ").strip()

        start_time = parse_time(start_time_str)
        end_time = parse_time(end_time_str)

        df, ds, meta = fetch_cdaweb_data(dataset, variables, start_time, end_time)

        print("\n--- DataFrame preview ---")
        print(df.head())

        print("\n--- Xarray dataset preview ---")
        print(ds)

        print("\n--- Metadata ---")
        for var, info in meta.items():
            print(f"{var}: {info}")

        if out_base:
            if "csv" in save_formats:
                df.to_csv(f"{out_base}.csv", index=False)
                print(f"Saved CSV: {out_base}.csv")
            if "netcdf" in save_formats:
                ds.to_netcdf(f"{out_base}.nc")
                print(f"Saved NetCDF: {out_base}.nc")

    else:
        print("Invalid choice. Exiting.")
        sys.exit(1)


if __name__ == "__main__":
    main()
