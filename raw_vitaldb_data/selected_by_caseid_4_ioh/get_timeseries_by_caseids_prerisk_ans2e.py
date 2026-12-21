import numpy as np
import pandas as pd
import os
import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
from utils import get_config
from utils import round_data_to_two_decimals, parse_arguments
from process import check_and_load_dataset_csv, load_timeseries_dict

import time

def setup_paths(config):
    tname_selection = config['tname_selection']
    trks_csv_path = config['paths']['trks_csv_path']
    cases_csv_path = config['paths']['cases_csv_path']
    labs_csv_path = config['paths']['labs_csv_path']
    tids_folder_path = config['paths']['tids_folder_path']
    ioh_dataset_csv_path = config['paths']['ioh_dataset_csv_path']


    try:
        dataset_folder_path = os.path.dirname(ioh_dataset_csv_path)
        os.makedirs(dataset_folder_path, exist_ok=True)

    except OSError as e:
        print(f"Error creating directory: {e}")

    return tname_selection, trks_csv_path, cases_csv_path, labs_csv_path, tids_folder_path, ioh_dataset_csv_path


def get_total_cases(trks_csv_path, tname_selection):

    df_trks = pd.read_csv(trks_csv_path)


    selected_tnames = [tname for tname, selected in tname_selection.items() if selected]
    caseids = list(
        set.intersection(*[
            set(df_trks[df_trks['tname'] == tname]['caseid'])
            for tname in selected_tnames
        ])
    )

    print('Combined {}, Total {} cases found'.format((selected_tnames), len(caseids)))

    return caseids

def process_caseids(dataset_name, caseids, tname_selection, config, cases_csv_path, timeseries_dataset_csv_path):

    selected_tnames = [tname for tname, selected in tname_selection.items() if selected]

    STIME = config['parameters']['STIME']


    df_cases = pd.read_csv(cases_csv_path)


    total_caseids = len(caseids)
    valid_cases = 0

    CASES_PER_FOLDER = 500
    for index, caseid in enumerate(caseids, start=1):
        print(f'loading {caseid} ({index}/{total_caseids})', end='...\n', flush=True)

        timeseries_dict = load_timeseries_dict(caseid, selected_tnames, STIME)


        high_missing_rate_series = [
            name for name, timeseries in timeseries_dict.items()
            if np.isnan(timeseries).mean() > 0.2
        ]

        if high_missing_rate_series:
            print(f"Case {caseid} skipped due to high missing rate in: {', '.join(high_missing_rate_series)}")
            continue


        aswh_pd = df_cases.loc[df_cases['caseid'] == caseid, ['age', 'sex', 'bmi', 'opstart', 'opend', 'anestart', 'aneend']]
        aswh = [aswh_pd['age'].values[0], 0 if aswh_pd['sex'].values[0].lower() == "m" else 1, aswh_pd['bmi'].values[0]]


        min_len = min(len(maps) for maps in timeseries_dict.values())


        time = np.arange(0, min_len) * STIME + STIME  
        df = pd.DataFrame({'time': time})


        for name, timeseries in timeseries_dict.items():
            df[name] = np.round(timeseries[:min_len], 2) 


        opstart_val = aswh_pd['opstart'].values[0]
        opend_val = aswh_pd['opend'].values[0]
        anestart_val = aswh_pd['anestart'].values[0]
        aneend_val = aswh_pd['aneend'].values[0]


        ane_duration = aneend_val - anestart_val
        if pd.isna(ane_duration) or ane_duration < 3600:
            print(f"Case {caseid} skipped because anesthesia duration is less than 1 hour ({ane_duration:.0f} seconds)")
            continue


        df = df[(df['time'] >= anestart_val) & (df['time'] <= aneend_val)]


        if len(df) == 0:
            print(f"Case {caseid} has no data within the anesthesia window; skipping")
            continue

        valid_cases += 1


        folder_index = (valid_cases - 1) // CASES_PER_FOLDER + 1
        temp_folder = f"{timeseries_dataset_csv_path}/folder_{folder_index}"
        os.makedirs(temp_folder, exist_ok=True)


        output_file = os.path.join(temp_folder, f"{caseid}_timeseries.csv")
        df.to_csv(output_file, index=False)
        print(f"Saved {caseid} to {output_file}")


    print(f"Extracted {valid_cases} valid cases in this run")

if __name__ == "__main__":
    start_time = time.time()


    args = parse_arguments()
    dataset_name = args.dataset_name
    config = get_config(dataset_name)
    tname_selection, trks_csv_path, cases_csv_path, labs_csv_path, tids_folder_path, timeseries_dataset_csv_path = setup_paths(config)
    caseids = get_total_cases(trks_csv_path, tname_selection)
    selected_tnames = [tname for tname, selected in tname_selection.items() if selected]


    process_caseids(dataset_name=dataset_name, 
                      caseids=caseids, 
                      tname_selection=tname_selection, 
                      config=config, 
                      cases_csv_path=cases_csv_path, 
                      timeseries_dataset_csv_path=timeseries_dataset_csv_path)
    print('Done!')

    end_time = time.time()
    elapsed_time = (end_time - start_time) / 60
    print(f"Execution time: {elapsed_time:.2f} minutes")
