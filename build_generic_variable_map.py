#!/usr/bin/env python3
"""
Build Generic Variable Map for MMS Data

This script queries CDAWeb's database to create a comprehensive mapping
from generic variable names (e.g., 'B_GSE', 'E_GSE', 'N_e') to the actual
CDAWeb variable names for each spacecraft and instrument.
"""

import json
import re
from cdasws import CdasWs
import socket

# Prefer IPv4
socket.setdefaulttimeout(60)
orig_getaddrinfo = socket.getaddrinfo

def getaddrinfo_ipv4(host, port, family=0, type=0, proto=0, flags=0):
    return orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)

socket.getaddrinfo = getaddrinfo_ipv4

# Initialize CDAWeb client
cdas = CdasWs(timeout=60)

def get_mms_datasets():
    """Get all MMS datasets from CDAWeb."""
    print("Fetching MMS datasets from CDAWeb...")
    datasets = cdas.get_datasets()
    
    mms_datasets = []
    for dataset in datasets:
        dataset_id = dataset.get('Id', '')
        if 'MMS' in dataset_id.upper():
            mms_datasets.append(dataset)
    
    print(f"Found {len(mms_datasets)} MMS datasets")
    return mms_datasets

def extract_spacecraft_instrument(dataset_id):
    """Extract spacecraft and instrument from dataset ID."""
    # Example: MMS1_FGM_SRVY_L2 -> spacecraft: MMS1, instrument: FGM
    parts = dataset_id.split('_')
    if len(parts) >= 2:
        spacecraft = parts[0]  # MMS1, MMS2, MMS3, MMS4
        instrument = parts[1]  # FGM, FPI, EDP, EIS, etc.
        return spacecraft, instrument
    return None, None

def analyze_variable_name(variable_name, description):
    """Analyze a variable name to determine its generic type."""
    var_lower = variable_name.lower()
    desc_lower = description.lower() if description else ""
    
    # Magnetic field variables
    if any(x in var_lower for x in ['b_gse', 'b_gsm', 'b_mag']) or 'magnetic field' in desc_lower:
        if 'gse' in var_lower:
            return 'B_GSE'
        elif 'gsm' in var_lower:
            return 'B_GSM'
        else:
            return 'B_MAG'
    
    # Electric field variables
    elif any(x in var_lower for x in ['e_gse', 'e_gsm']) or 'electric field' in desc_lower:
        if 'gse' in var_lower:
            return 'E_GSE'
        elif 'gsm' in var_lower:
            return 'E_GSM'
        else:
            return 'E_FIELD'
    
    # Plasma density
    elif any(x in var_lower for x in ['density', 'n_e', 'n_i', 'np']) or 'density' in desc_lower:
        if 'electron' in desc_lower or 'e_' in var_lower:
            return 'N_e'
        elif 'ion' in desc_lower or 'i_' in var_lower:
            return 'N_i'
        else:
            return 'N_PLASMA'
    
    # Plasma velocity
    elif any(x in var_lower for x in ['velocity', 'v_e', 'v_i', 'vp']) or 'velocity' in desc_lower:
        if 'electron' in desc_lower or 'e_' in var_lower:
            return 'V_e'
        elif 'ion' in desc_lower or 'i_' in var_lower:
            return 'V_i'
        else:
            return 'V_PLASMA'
    
    # Plasma temperature
    elif any(x in var_lower for x in ['temperature', 't_e', 't_i', 'temp']) or 'temperature' in desc_lower:
        if 'electron' in desc_lower or 'e_' in var_lower:
            return 'T_e'
        elif 'ion' in desc_lower or 'i_' in var_lower:
            return 'T_i'
        else:
            return 'T_PLASMA'
    
    # Pressure
    elif 'pressure' in var_lower or 'pressure' in desc_lower:
        if 'electron' in desc_lower or 'e_' in var_lower:
            return 'P_e'
        elif 'ion' in desc_lower or 'i_' in var_lower:
            return 'P_i'
        else:
            return 'P_PLASMA'
    
    # Time/epoch
    elif 'epoch' in var_lower or 'time' in var_lower:
        return 'TIME'
    
    # Default case
    return None

def build_generic_variable_map():
    """Build the comprehensive generic variable map."""
    print("Building generic variable map...")
    
    mms_datasets = get_mms_datasets()
    generic_map = {}
    
    for dataset in mms_datasets:
        dataset_id = dataset['Id']
        spacecraft, instrument = extract_spacecraft_instrument(dataset_id)
        
        if not spacecraft or not instrument:
            continue
            
        print(f"\nProcessing {dataset_id}...")
        
        try:
            variables = cdas.get_variables(dataset_id)
            if not variables:
                continue
                
            for var_info in variables:
                # Extract variable name and description
                var_name = None
                for key in ['name', 'Name', 'Variable', 'variable', 'param', 'id']:
                    if key in var_info:
                        var_name = var_info[key]
                        break
                
                if not var_name:
                    continue
                    
                description = var_info.get('description', var_info.get('desc', var_info.get('long_name', '')))
                
                # Analyze the variable to determine its generic type
                generic_type = analyze_variable_name(var_name, description)
                
                if generic_type:
                    # Create the mapping
                    if generic_type not in generic_map:
                        generic_map[generic_type] = {}
                    
                    # Map: generic_type -> spacecraft -> instrument -> full_variable_name
                    if spacecraft not in generic_map[generic_type]:
                        generic_map[generic_type][spacecraft] = {}
                    
                    if instrument not in generic_map[generic_type][spacecraft]:
                        generic_map[generic_type][spacecraft][instrument] = []
                    
                    generic_map[generic_type][spacecraft][instrument].append({
                        'full_name': var_name,
                        'description': description,
                        'dataset': dataset_id
                    })
                    
        except Exception as e:
            print(f"Error processing {dataset_id}: {e}")
            continue
    
    return generic_map

def save_generic_variable_map(generic_map, filename='generic_variable_map.json'):
    """Save the generic variable map to a JSON file."""
    print(f"\nSaving generic variable map to {filename}...")
    
    with open(filename, 'w') as f:
        json.dump(generic_map, f, indent=2)
    
    print(f"✅ Generic variable map saved to {filename}")
    
    # Print summary
    print("\n=== Generic Variable Map Summary ===")
    for generic_type, spacecrafts in generic_map.items():
        print(f"\n{generic_type}:")
        for spacecraft, instruments in spacecrafts.items():
            print(f"  {spacecraft}:")
            for instrument, variables in instruments.items():
                print(f"    {instrument}: {len(variables)} variables")

def main():
    """Main function to build and save the generic variable map."""
    print("=== MMS Generic Variable Map Builder ===\n")
    
    try:
        generic_map = build_generic_variable_map()
        save_generic_variable_map(generic_map)
        
        print("\n🎉 Generic variable map creation completed successfully!")
        
    except Exception as e:
        print(f"❌ Error creating generic variable map: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    exit(main())
