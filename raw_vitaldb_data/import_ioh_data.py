import argparse
import json
import psycopg2
from psycopg2 import extras
import os
import math
from tqdm import tqdm

def clean_float(text):
    try:
        val = float(text)
        if math.isinf(val) or math.isnan(val):
            return None
        return val
    except ValueError:
        return None

def repair_json(line, parse_constant=None, parse_float=None):

    clean_line = line.replace('\x00', '').strip()

    try:
        return json.loads(clean_line, parse_constant=parse_constant, parse_float=parse_float)
    except json.JSONDecodeError:
        pass

    last_comma = clean_line.rfind(',')
    last_open_sq = clean_line.rfind('[')
    last_open_cur = clean_line.rfind('{')

    cut_pos = -1
    keep_delimiter = False

    if last_comma > last_open_sq and last_comma > last_open_cur:
        cut_pos = last_comma
        keep_delimiter = False
    else:
        cut_pos = max(last_open_sq, last_open_cur)
        keep_delimiter = True

    if cut_pos == -1:

         raise ValueError("Repair failed: No delimiters found")

    if keep_delimiter:
        truncated = clean_line[:cut_pos+1]
    else:
        truncated = clean_line[:cut_pos]

    stack = []
    for char in truncated:
        if char == '{': stack.append('}')
        elif char == '[': stack.append(']')
        elif char == '}' or char == ']':
            if stack: stack.pop()

    repaired = truncated + "".join(reversed(stack))

    try:
        return json.loads(repaired, parse_constant=parse_constant, parse_float=parse_float)
    except Exception as e:
        raise ValueError(f"Repair failed after truncation: {e}")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--src-host", required=True)
    parser.add_argument("--src-port", type=int, required=True)
    parser.add_argument("--src-dbname", required=True)
    parser.add_argument("--src-user", required=True)
    parser.add_argument("--src-password", required=True)

    parser.add_argument("--dest-schema", default="data_process")
    parser.add_argument("--dest-table", default="vitals_ioh_timeline")

    parser.add_argument("--input-file", default="output/vitals_ioh_timeline.jsonl")

    parser.add_argument("--no-write", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    args = parser.parse_args()

    conn = psycopg2.connect(
        host=args.src_host,
        port=args.src_port,
        dbname=args.src_dbname,
        user=args.src_user,
        password=args.src_password
    )
    conn.autocommit = False

    error_log_file = "./output/import_errors.log"

    try:
        with conn.cursor() as cur:

            if not os.path.exists(args.input_file):

                base_dir = os.path.dirname(os.path.abspath(__file__))
                alt_path = os.path.join(base_dir, args.input_file)
                if os.path.exists(alt_path):
                    args.input_file = alt_path
                else:
                    print(f"Warning: Input file not found: {args.input_file}")
                    raise FileNotFoundError(f"Input file not found: {args.input_file}")

            print(f"Reading schema from {args.input_file}...")

            dynamic_keys = []
            original_keys = []

            with open(args.input_file, 'r', encoding='utf-8') as f:
                line = f.readline()
                if line:
                    try:

                        record = json.loads(line, parse_constant=lambda x: None, parse_float=clean_float)
                        all_keys = list(record.keys())
                        fixed_keys = {'caseid', 'anestart', 'aneend', 'chart_times'}
                        original_keys = [k for k in all_keys if k not in fixed_keys]
                        dynamic_keys = [k.lower() for k in original_keys]

                        if len(set(dynamic_keys)) != len(dynamic_keys):
                            raise ValueError(f"Column name collision after lowercasing: {original_keys} -> {dynamic_keys}")

                        print(f"Detected dynamic waveform columns (original): {original_keys}")
                        print(f"Mapped to lowercase columns: {dynamic_keys}")
                    except json.JSONDecodeError as e:
                        print(f"Error reading schema from first line: {e}")
                        raise
                else:
                    raise ValueError("Input file is empty")

            print(f"Counting lines in {args.input_file}...")
            with open(args.input_file, 'r', encoding='utf-8') as f:
                 total_lines = sum(1 for _ in f)

            print(f"Reading data from {args.input_file}...")
            data = []
            error_count = 0

            with open(error_log_file, 'w', encoding='utf-8') as err_f:
                err_f.write(f"Error log for {args.input_file}\n")

                with open(args.input_file, 'r', encoding='utf-8') as f:
                    for i, line in tqdm(enumerate(f), total=total_lines, desc="Processing"):
                        if not line.strip():
                            continue
                        try:

                            record = json.loads(line, parse_constant=lambda x: None, parse_float=clean_float)

                            caseid = int(record.get('caseid'))
                            anestart = int(record.get('anestart')) if record.get('anestart') is not None else None
                            aneend = int(record.get('aneend')) if record.get('aneend') is not None else None

                            chart_times = record.get('chart_times')
                            if chart_times is not None:
                                chart_times_json = json.dumps(chart_times)
                            else:
                                chart_times_json = None

                            row = [caseid, anestart, aneend, chart_times_json]

                            for key in original_keys:
                                val = record.get(key)
                                if val is not None:
                                    val_json = json.dumps(val)
                                else:
                                    val_json = None
                                row.append(val_json)

                            data.append(tuple(row))
                        except (json.JSONDecodeError, ValueError, TypeError) as e:
                            error_count += 1
                            err_msg = f"Error decoding line {i+1}: {e}"
                            err_f.write(err_msg + "\n")
                            continue

            total = len(data)
            print(f"Loaded {total} records from file. (Skipped {error_count} error lines)")

            if not args.no_write:
                ds = args.dest_schema
                dt = args.dest_table

                cur.execute(f"CREATE SCHEMA IF NOT EXISTS {ds}")

                create_sql = f"""
                    CREATE TABLE IF NOT EXISTS {ds}.{dt} (
                        caseid INTEGER PRIMARY KEY,
                        anestart INTEGER,
                        aneend INTEGER,
                        chart_times JSONB
                """

                for key in dynamic_keys:
                    create_sql += f', "{key}" JSONB'
                create_sql += ")"

                cur.execute(create_sql)

                print(f"Inserting into {ds}.{dt}...")

                cols = ["caseid", "anestart", "aneend", "chart_times"] + [f'"{k}"' for k in dynamic_keys]
                placeholders = ["%s"] * len(cols)
                cols_str = ", ".join(cols)
                placeholders_str = ", ".join(placeholders)

                update_set = [f"anestart = EXCLUDED.anestart", f"aneend = EXCLUDED.aneend", f"chart_times = EXCLUDED.chart_times"]
                for key in dynamic_keys:
                    update_set.append(f'"{key}" = EXCLUDED."{key}"')
                update_str = ", ".join(update_set)

                insert_sql = f"""
                    INSERT INTO {ds}.{dt} ({cols_str})
                    VALUES ({placeholders_str})
                    ON CONFLICT (caseid) DO UPDATE
                    SET {update_str}
                """

                extras.execute_batch(
                    cur,
                    insert_sql,
                    data,
                    page_size=100
                )
                conn.commit()
                print("Data insertion completed.")

            dest_count = None
            if not args.no_write:
                cur.execute("SELECT to_regclass(%s)", (f"{ds}.{dt}",))
                reg = cur.fetchone()[0]
                if reg:
                    if args.analyze:
                        cur.execute(f"ANALYZE {ds}.{dt}")
                    cur.execute(f"SELECT COUNT(*) FROM {ds}.{dt}")
                    dest_count = cur.fetchone()[0]

            print({
                "dest": {"schema": args.dest_schema, "table": args.dest_table},
                "total_read": total,
                "write": not args.no_write,
                "analyze": args.analyze,
                "dest_count": dest_count,
                "dynamic_columns": dynamic_keys
            })

    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()

if __name__ == "__main__":

    main()
