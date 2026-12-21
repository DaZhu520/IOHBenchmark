import os
import sys
from turtle import pd
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values, Json
from tqdm import tqdm

parent_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(parent_dir)


BATCH_SIZE = 100


def detect_ioh(map_json, time_json, anes_start, stime, threshold=65.0, duration=60):
    if not map_json or not time_json or len(map_json) != len(time_json):
        return 0, None

    ioh_occurred = 0
    onset_time = None
    current_streak = 0

    for i in range(len(map_json)):
        if map_json[i] is None:
            current_streak = 0
            continue
        if map_json[i] < threshold:
            current_streak += 1
            if current_streak >= int(duration // stime) and not ioh_occurred:
                ioh_occurred = 1

                onset_time = time_json[i - 1]
        else:
            current_streak = 0

    if ioh_occurred:

        onset_offset = (onset_time - anes_start) / 60.0
        return 1, onset_offset
    else:
        return 0, None

def valid_filter(caseid, ART_DBP, ART_MBP, ART_SBP, ETCO2, VENT_MAWP, HR):
    is_valid = True


    signals = [ART_DBP, ART_MBP, ART_SBP, ETCO2, VENT_MAWP, HR]
    signals_name = ['ART_DBP', 'ART_MBP', 'ART_SBP', 'ETCO2', 'VENT_MAWP', 'HR']

    for sig, sig_name in zip(signals, signals_name):
        if sig is None:

            is_valid = False
            break

        n = len(sig)
        if n == 0:
            is_valid = False
            break

        none_count = sum(v is None for v in sig)


        if none_count > 0.2 * n:
            is_valid = False
            print(f"  caseid{caseid} - {sig_name}: missing-data rate too high; skipping")
            break

    return is_valid

def range_valid_filter(ART_DBP, ART_MBP, ART_SBP, ETCO2, VENT_MAWP, HR):

    def process(data, min_v=None, max_v=None):

        processed = []
        for d in data:

            if d is not None:
                if (min_v is not None and d < min_v) or (max_v is not None and d > max_v):
                    d = None
            processed.append(d)
        return processed


    ART_DBP_processed = process(ART_DBP, 0, 165)


    ART_SBP_processed = process(ART_SBP, 45, 270)


    ART_MBP_processed = process(ART_MBP, 40, 150)


    ETCO2_processed = process(ETCO2, 17.5, 67.5)


    VENT_MAWP_processed = process(VENT_MAWP, 0, 52.5)


    HR_processed = process(HR, 30, 150)

    return (ART_DBP_processed, ART_MBP_processed, ART_SBP_processed, ETCO2_processed, VENT_MAWP_processed,
            HR_processed)


def ioh_dataset_1_valid(conn_read, conn_write):


    cur_count = conn_read.cursor()
    cur_count.execute("""SELECT COUNT(*)
        FROM data_process.vitals_ioh_intraop_timeline v
        JOIN data_process.cases_filter cf  ON v.caseid = cf.caseid
        WHERE cf.opname NOT LIKE '%transplant%'
        AND cf.emop = 0""")
    total_rows = cur_count.fetchone()[0]
    cur_count.close()

    cur_in = conn_read.cursor(name='ioh_dataset')
    cur_out = conn_write.cursor()


    sql = """SELECT v.caseid, v.subjectid, v.anestart, v.aneend, v.chart_times, 
        v."solar8000/art_dbp", v."solar8000/art_mbp", v."solar8000/art_sbp", v."solar8000/etco2", v."solar8000/vent_mawp", v."solar8000/hr",
        cf.age, cf.sex, cf.bmi, cf.asa
        FROM data_process.vitals_ioh_intraop_timeline v
        JOIN data_process.cases_filter cf ON v.caseid = cf.caseid
        WHERE cf.opname NOT LIKE '%transplant%'
        AND cf.emop = 0"""

    cur_in.itersize = BATCH_SIZE
    cur_in.execute(sql)

    total_inserted = 0
    pbar = tqdm(total=total_rows, desc="Process 1: Valid Filtering")
    while True:
        rows = cur_in.fetchmany(BATCH_SIZE)
        if not rows:
            break

        pbar.update(len(rows))
        data_to_insert = []
        for row in rows:
            (caseid, subjectid, anestart, aneend, chart_times, 
             Solar8000_ART_DBP, Solar8000_ART_MBP, Solar8000_ART_SBP, Solar8000_ETCO2, Solar8000_VENT_MAWP, Solar8000_HR,
             age, sex, bmi, asa) = row

            sex = 1 if sex == 'F' else 0

            if (anestart is None) or (aneend is None) or ((aneend - anestart) < 3600) or (anestart >= aneend):
                if anestart is None:
                    print(f"  - Missing anesthesia start time; skipping (caseid={caseid})")
                if aneend is None:
                    print(f"  - Missing anesthesia end time; skipping (caseid={caseid})")
                if (aneend - anestart) < 3600:
                    print(f"  - Anesthesia duration is less than 1 hour; skipping (caseid={caseid})")
                if anestart >= aneend:
                    print(f"  - Anesthesia start time is later than end time; skipping (caseid={caseid})")
                continue

            try:
                Solar8000_ART_DBP, Solar8000_ART_MBP, Solar8000_ART_SBP, Solar8000_ETCO2, Solar8000_VENT_MAWP, Solar8000_HR = range_valid_filter(
                    Solar8000_ART_DBP, Solar8000_ART_MBP, Solar8000_ART_SBP, Solar8000_ETCO2, Solar8000_VENT_MAWP, Solar8000_HR)

                ioh_label, ioh_time_min = detect_ioh(Solar8000_ART_MBP, chart_times, anestart, stime=2, threshold=65.0, duration=60)


                is_valid = valid_filter(caseid,
                    Solar8000_ART_DBP, Solar8000_ART_MBP, Solar8000_ART_SBP, Solar8000_ETCO2, Solar8000_VENT_MAWP, Solar8000_HR)

            except Exception as e:
                print(f"  - Data processing error; skipping (caseid={caseid}): {e}")
                continue

            if is_valid:
                data_to_insert.append((
                    caseid, subjectid, 2, anestart, aneend, 
                    Json(chart_times), age, sex, bmi, asa,
                    Json(Solar8000_ART_DBP), Json(Solar8000_ART_MBP), Json(Solar8000_ART_SBP), Json(Solar8000_ETCO2), Json(Solar8000_VENT_MAWP), Json(Solar8000_HR),
                    ioh_label, ioh_time_min
                ))


        if data_to_insert:
            execute_values(cur_out, """
                    INSERT INTO data_process.ioh_dataset (
                    caseid, subjectid, stime, anes_start, anes_end, 
                    "time", age, sex, bmi, asa, 
                    solar8000_art_dbp, solar8000_art_mbp, solar8000_art_sbp, solar8000_etco2, solar8000_vent_mawp, solar8000_hr, 
                    ioh_label, ioh_time_min
                ) VALUES %s
            """, data_to_insert)

            total_inserted += len(data_to_insert)
            conn_write.commit()
            pbar.set_postfix(inserted=total_inserted)

    pbar.close()
    cur_in.close()
    cur_out.close()
    conn_read.close()
    conn_write.close()
    print(f"\nProcess 1 completed. Inserted {total_inserted} records.")


if __name__ == "__main__":


    DB_CONFIG = {
        "host": os.environ["PGHOST"],
        "port": os.environ["PGPORT"],
        "database": os.environ["PGDATABASE"],
        "user": os.environ["PGUSER"],
        "password": os.environ["PGPASSWORD"]
    }
    conn_read = psycopg2.connect(**DB_CONFIG)
    conn_write = psycopg2.connect(**DB_CONFIG)
    ioh_dataset_1_valid(conn_read, conn_write)
