import os
import json
import psycopg2
from psycopg2 import OperationalError
from tqdm import tqdm
from decimal import Decimal


def create_connection():

    try:
        conn = psycopg2.connect(
            host=os.environ["PGHOST"],
            port=os.environ["PGPORT"],
            database=os.environ["PGDATABASE"],
            user=os.environ["PGUSER"],
            password=os.environ["PGPASSWORD"]
        )
        print("Database connection established.")
        return conn
    except OperationalError:
        print("Database connection failed.")
        return None


def process_table_to_jsonl(connection, output_file_path):

    query = """
    SELECT caseid, stime, "time", age, sex, bmi, asa,
           solar8000_art_dbp, solar8000_art_mbp, solar8000_art_sbp,
           solar8000_etco2, solar8000_vent_mawp, solar8000_hr
    FROM data_process.ioh_dataset
    """

    cursor = connection.cursor()
    try:
        cursor.execute(query)
        rows = cursor.fetchall()
        print(f"Retrieved {len(rows)} records.")

        with open(output_file_path, 'w', encoding='utf-8') as f:
            for row in tqdm(rows, desc="Converting to JSONL"):
                try:
                    record = {
                        "id": row[0],
                        "stime": row[1],
                        "time": row[2] if row[2] is not None else "",
                        "age": float(row[3]) if row[3] is not None else None,
                        "sex": int(row[4]) if row[4] is not None else None,
                        "bmi": float(row[5]) if row[5] is not None else None,
                        "asa": int(row[6]) if (row[6] is not None and not row[6].is_nan()) else None,
                        "ART_DBP": row[7] if row[7] is not None else [],
                        "ART_MBP": row[8] if row[8] is not None else [],
                        "ART_SBP": row[9] if row[9] is not None else [],
                        "ETCO2": row[10] if row[10] is not None else [],
                        "VENT_MAWP": row[11] if row[11] is not None else [],
                        "HR": row[12] if row[12] is not None else []
                    }
                    f.write(json.dumps(record, ensure_ascii=False) + '\n')
                except Exception as e:
                    print(f"Record conversion failed (ID: {row[0]}): {e}")
                    continue

        print(f"Conversion completed. Output file: {output_file_path}")

    except Exception as e:
        print(f"Query or conversion failed: {e}")
    finally:
        cursor.close()


if __name__ == "__main__":


    output_file = "VitalDB_20251220/ioh_dataset_vitaldb_1810.jsonl"
    conn = create_connection()
    if conn:
        process_table_to_jsonl(conn, output_file)
        conn.close()
        print("Database connection closed.")
