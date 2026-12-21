import argparse
import psycopg2
import json
import math

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-host", required=True)
    parser.add_argument("--src-port", type=int, required=True)
    parser.add_argument("--src-dbname", required=True)
    parser.add_argument("--src-user", required=True)
    parser.add_argument("--src-password", required=True)

    parser.add_argument("--cases-schema", default="data_process")
    parser.add_argument("--cases-table", default="cases_filter")

    parser.add_argument("--vitals-schema", default="data_process")
    parser.add_argument("--vitals-table", default="vitals_ioh_timeline")

    parser.add_argument("--dest-schema", default="data_process")
    parser.add_argument("--dest-table", default="vitals_ioh_intraop_timeline")

    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()


    waveform_cols = [
        "solar8000/art_dbp",
        "solar8000/art_mbp",
        "solar8000/art_sbp",
        "solar8000/etco2",
        "solar8000/vent_mawp",
        "solar8000/hr"
    ]

    conn = psycopg2.connect(
        host=args.src_host, 
        port=args.src_port, 
        dbname=args.src_dbname, 
        user=args.src_user, 
        password=args.src_password
    )
    conn.autocommit = True

    try:
        with conn.cursor() as cur:
            cases_tbl = f"{args.cases_schema}.{args.cases_table}"
            vitals_tbl = f"{args.vitals_schema}.{args.vitals_table}"
            dest_tbl = f"{args.dest_schema}.{args.dest_table}"


            cur.execute(f"CREATE SCHEMA IF NOT EXISTS {args.dest_schema}")


            cols_def = ", ".join([f'"{col}" JSONB' for col in waveform_cols])
            cur.execute(f"""
                CREATE TABLE IF NOT EXISTS {dest_tbl} (
                    caseid INTEGER,
                    subjectid INTEGER,
                    anestart INTEGER,
                    aneend INTEGER,
                    chart_times JSONB,
                    {cols_def}
                )
            """)


            cur.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {args.dest_table}_unq ON {dest_tbl} (caseid)")

            print("Fetching cases...")

            cur.execute(f"""
                SELECT c.caseid, c.subjectid, c.anestart, c.aneend
                FROM {cases_tbl} c
                WHERE c.anestart IS NOT NULL AND c.aneend IS NOT NULL
                ORDER BY c.caseid
            """)
            cases = cur.fetchall()

            total_cases = len(cases)
            processed = 0
            inserted = 0

            for c in cases:
                caseid = c[0]
                subjectid = c[1]
                anestart = int(float(c[2]))
                aneend = int(float(c[3]))

                processed += 1
                if processed % 100 == 0:
                    print(f"Processed {processed}/{total_cases} cases...")


                cur.execute(f"SELECT 1 FROM {dest_tbl} WHERE caseid = %s", (caseid,))
                if cur.fetchone():
                    continue


                select_cols = ", ".join([f'"{col}"' for col in waveform_cols])


                query = f'SELECT chart_times, {select_cols} FROM {vitals_tbl} WHERE caseid = %s'
                cur.execute(query, (caseid,))
                row = cur.fetchone()


                if not row or row[0] is None:
                    src_chart_times = []
                    src_values_list = [[] for _ in waveform_cols]
                else:
                    src_chart_times = row[0]

                    src_values_list = []
                    for val in row[1:]:
                        src_values_list.append(val if val is not None else [])


                data_maps = [{} for _ in waveform_cols]


                for i, src_values in enumerate(src_values_list):
                    if len(src_chart_times) == len(src_values):
                        for t, v in zip(src_chart_times, src_values):
                            if t is not None:
                                data_maps[i][int(t)] = v


                if anestart % 2 != 0:
                    target_start = anestart + 1
                else:
                    target_start = anestart

                target_end = aneend

                valid_times = []

                valid_values_list = [[] for _ in waveform_cols]


                if target_start <= target_end:
                    for t in range(target_start, target_end + 1, 2):
                        valid_times.append(t)

                        for i in range(len(waveform_cols)):
                            val = data_maps[i].get(t)

                            if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
                                val = None
                            valid_values_list[i].append(val)

                if valid_times:

                    insert_cols = ["caseid", "subjectid", "anestart", "aneend", "chart_times"] + [f'"{col}"' for col in waveform_cols]
                    placeholders = ["%s"] * len(insert_cols)

                    cols_str = ", ".join(insert_cols)
                    placeholders_str = ", ".join(placeholders)

                    values_to_insert = [caseid, subjectid, anestart, aneend, json.dumps(valid_times)]
                    for valid_values in valid_values_list:
                        values_to_insert.append(json.dumps(valid_values))

                    insert_query = f'INSERT INTO {dest_tbl} ({cols_str}) VALUES ({placeholders_str})'
                    cur.execute(insert_query, tuple(values_to_insert))
                    inserted += 1

            print(f"Completed. Processed: {processed}, Inserted: {inserted}")

            if args.analyze:
                cur.execute(f"ANALYZE {dest_tbl}")

    except Exception as e:
        print(f"Error: {e}")
        raise e
    finally:
        conn.close()

if __name__ == "__main__":

    main()
