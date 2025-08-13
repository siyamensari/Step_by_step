# cdaweb_fetch.py
from datetime import datetime, timezone
import pandas as pd
import xarray as xr
from cdasws import CdasWs
import socket
import requests

# Prefer IPv4
socket.setdefaulttimeout(60)  # global timeout for sockets
orig_getaddrinfo = socket.getaddrinfo
def getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    return orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = getaddrinfo_ipv4

try:
    resp = requests.get("https://cdaweb.gsfc.nasa.gov", timeout=30)
    print(f"Connectivity test to cdaweb.gsfc.nasa.gov: {resp.status_code}")
except Exception as e:
    print(f"Failed to connect to cdaweb.gsfc.nasa.gov: {e}")
    exit(1)

# Create CDAWeb client with higher timeout
cdas = CdasWs(timeout=60)

def fetch_cdaweb_data(dataset_id: str, variables: list, start_time, end_time):
    """
    Fetch CDAWeb data from dataset_id for given variables and time range.
    Preserves vector structure in xarray dataset.
    """
    cdas = CdasWs()

    # get_data expects either datetime objects or ISO 8601 strings
    meta, data = cdas.get_data(dataset_id, variables, start_time, end_time)

    # Build DataFrame
    df = pd.DataFrame()
    if "Epoch" in data:
        df["Epoch"] = pd.to_datetime(data["Epoch"])
    for var in variables:
        arr = data.get(var)
        if arr is not None:
            df[var] = list(arr) if hasattr(arr, "__len__") else arr

    # Build xarray Dataset with component dimension if vector data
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
    # ---- User input ----
    dataset = input("Enter dataset ID: ").strip()
    variables = [v.strip() for v in input("Enter variables (comma-separated): ").split(",")]

    start_time_str = input("Enter start time (ISO8601, e.g., 2017-07-17T15:00:00Z): ").strip()
    end_time_str = input("Enter end time (ISO8601, e.g., 2017-07-17T15:15:00Z): ").strip()

    save_formats = input("Save formats? (csv, netcdf, or leave blank): ").strip().lower().split()
    out_base = input("Enter output file base name (without extension, leave blank for skip save): ").strip()

    # ---- Convert to datetime ----
    def parse_time(tstr):
        if tstr.endswith("Z"):
            return datetime.strptime(tstr, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        else:
            raise ValueError("Time must end with 'Z' (UTC). Example: 2017-07-17T15:00:00Z")

    start_time = parse_time(start_time_str)
    end_time = parse_time(end_time_str)

    # ---- Fetch ----
    df, ds, meta = fetch_cdaweb_data(dataset, variables, start_time, end_time)

    # ---- Output preview ----
    print("\n--- DataFrame preview ---")
    print(df.head())

    print("\n--- Xarray dataset preview ---")
    print(ds)

    print("\n--- Metadata ---")
    for var, info in meta.items():
        print(f"{var}: {info}")

    # ---- Save ----
    if out_base:
        if "csv" in save_formats:
            df.to_csv(f"{out_base}.csv", index=False)
            print(f"Saved CSV: {out_base}.csv")
        if "netcdf" in save_formats:
            ds.to_netcdf(f"{out_base}.nc")
            print(f"Saved NetCDF: {out_base}.nc")


if __name__ == "__main__":
    main()
