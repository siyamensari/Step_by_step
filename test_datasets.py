from cdasws import CdasWs
import pandas as pd

cdas = CdasWs()

dataset_id = "MMS1_FGM_SRVY_L2"
variables = ["mms1_fgm_b_gse_srvy_l2"]  # Corrected variable name
start_time = "2017-07-17T15:00:00Z"
end_time = "2017-07-17T15:10:00Z"

meta, data = cdas.get_data(dataset_id, variables, start_time, end_time)

print(data.keys())  # See what variables are available

# mms1_fgm_b_gse_srvy_l2 is likely a vector with 4 components
vec = data['mms1_fgm_b_gse_srvy_l2']
# Create DataFrame with 4 columns for the vector components
vec_df = pd.DataFrame(vec, columns=[f'mms1_fgm_b_gse_srvy_l2_{i+1}' for i in range(vec.shape[1])])
df = pd.DataFrame({'Time': data['Epoch']})
df = pd.concat([df, vec_df], axis=1)

print(df.head())
