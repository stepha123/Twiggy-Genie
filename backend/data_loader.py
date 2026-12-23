
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"


def load_json(filename):
    file_path = DATASET_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")
intents = load_json("intents.json")

print("Dataset loaded successfully!")
print("Restaurants:", len(restaurants))
print("Dishes:", len(dishes))
print("Intents:", len(intents))
