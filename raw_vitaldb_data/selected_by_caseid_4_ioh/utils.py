import numpy as np
import yaml
from datetime import datetime
from pathlib import Path
import argparse

def round_data_to_two_decimals(data):
    return np.where(np.isnan(data), data, np.round(data, 2))

def timestamp_to_datetime(timestamp: int) -> str:

    dt = datetime.fromtimestamp(timestamp)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000Z")

def datetime_to_timestamp(date_str: str) -> int:

    dt = datetime.strptime(date_str, "%Y-%m-%dT%H:%M:%S.000Z")
    return int(dt.timestamp())

def load_config(dataset_name):


    config_dir = Path(__file__).parent / "config"
    config_dic = {}
    if dataset_name == "all":

        for config_file in config_dir.glob("*.yaml"):
            with open(config_file, 'r', encoding='utf-8') as file:
                config_dic[config_file.stem] = yaml.safe_load(file)
    else:

        for config_file in config_dir.glob(f"*{dataset_name}*.yaml"):
            with open(config_file, 'r', encoding='utf-8') as file:
                config_dic[config_file.stem] = yaml.safe_load(file)
    return config_dic

def get_config(dataset_name):
    config_dic = load_config(dataset_name)
    return config_dic[f'{dataset_name}']

def parse_arguments():
    parser = argparse.ArgumentParser(description='Process VitalDB IOH dataset.')
    parser.add_argument('--dataset_name', type=str, default='invasive_group_test', help='Name of the dataset')
    return parser.parse_args()
