import argparse, json
from .data import load_csv
from .model import train_model
from .config import settings
p=argparse.ArgumentParser(); p.add_argument("--data",default=settings.dataset_path); args=p.parse_args()
result=train_model(load_csv(args.data)); print(json.dumps(result,indent=2))
