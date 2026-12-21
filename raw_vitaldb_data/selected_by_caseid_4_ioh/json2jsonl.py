import json
import jsonlines


def convert_json_to_jsonl(json_file, jsonl_file):

    with open(json_file, 'r', encoding="utf-8") as file:
        data = json.load(file)


    with jsonlines.open(jsonl_file, 'w') as writer:
        for item in data:
            writer.write(item)


json_file_path= "/home/share/datasets/ioh/VitalDB/processed/timeseries_by_caseids_prerisk/ANS2E_IOH/vitals_ioh_timeline.json"
jsonl_file_path= "/home/share/datasets/ioh/VitalDB/processed/timeseries_by_caseids_prerisk/ANS2E_IOH/vitals_ioh_timeline.jsonl"


convert_json_to_jsonl(json_file_path, jsonl_file_path)
