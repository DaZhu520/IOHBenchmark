import os
from pathlib import Path
import pandas as pd
import numpy as np

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))
import data_prep.VitalDB.vitaldb_local as vitaldb


dftrks = None
dfci = None

def load_static_info(cases_csv_path, caseid, basic_info_fields):


    global dfci
    if dfci is None:
        dfci = pd.read_csv(cases_csv_path)

    if not caseid:
        return None

    case_info = dfci.loc[dfci['caseid'] == caseid, basic_info_fields]

    return case_info.values.tolist()[0]

def check_trk(tids_folder_path, tid):


    tid_path = f"{tids_folder_path}/{tid}.csv"

    try:

        if not os.path.exists(tid_path):
            raise FileNotFoundError(f"{tid_path} does not exist")


        dtvals = pd.read_csv(tid_path, na_values='-nan(ind)', dtype=np.float32).values


        if len(dtvals) == 0:
            print(f"Warning: {tid_path} is empty")
            return None
    except FileNotFoundError as e:

        print(f"Warning: {e}")
        return None
    except pd.errors.EmptyDataError:

        print(f"Warning: {tid_path} is empty")
        return None
    except Exception as e:

        print(f"An error occurred: {e}")
        return None

    return tid

def load_case_tids(trks_csv_path, tids_folder_path, caseid, track_names):


    global dftrks

    if not caseid:
        return None

    if dftrks is None:
        dftrks = pd.read_csv(trks_csv_path)

    if isinstance(track_names, str):
        if track_names.find(','):
            track_names = track_names.split(',')
        else:
            track_names = [track_names]

    tids = []
    for dtname in track_names:
        tid_values = dftrks.loc[(dftrks['caseid'] == caseid) & (dftrks['tname'].str.endswith(dtname)), 'tid'].values
        if len(tid_values):
            tid = check_trk(tids_folder_path, tid_values[0])
            tids.append(tid)
        else:
            tids.append(None)

    return tids

def down_load_trks(tids_folder_path, tids, selected_tnames):
    output_folder_path = Path(__file__).parent.parent / "output/samples/Invasive_group"
    os.makedirs(output_folder_path, exist_ok=True)

    for id, tid in enumerate(tids):
        if tid is None:
            continue
        trk_path = f"{tids_folder_path}/{tid}.csv"
        if not os.path.exists(trk_path):
            print(f"Warning: {trk_path} does not exist")
            return None


        data = pd.read_csv(trk_path, na_values='-nan(ind)', dtype=np.float32)


        re_tname = selected_tnames[id].replace('/', '_')


        output_path = f"{output_folder_path}/{id}_{re_tname}_{tid}.csv"
        pd.DataFrame(data).to_csv(output_path, index=False)


def check_and_load_dataset_csv(file_path):


    max_processed_caseids = 0
    processed_caseids = []


    if os.path.exists(file_path):

        if os.path.getsize(file_path) == 0:

            os.remove(file_path)
            print(f"File {file_path} is empty and has been deleted.")
        else:
            try:

                existing_data = pd.read_csv(file_path)
                if existing_data.empty:
                    raise pd.errors.EmptyDataError("File contains no data")
                processed_caseids = existing_data['caseid'].unique().tolist()
                max_processed_caseids = max(processed_caseids)
                print(f"File {file_path} exists and is non-empty. Data loaded.")
            except pd.errors.EmptyDataError:
                print(f"File {file_path} contains no data and has been deleted.")
                os.remove(file_path)
    else:
        print(f"File {file_path} does not exist.")

    return max_processed_caseids


def load_timeseries_dict(caseid, selected_tnames, STIME):


    timeseries_dict = {
        tname: vitaldb.load_case(caseid, [tname], STIME).flatten()
        for tname in selected_tnames
    }
    return timeseries_dict
