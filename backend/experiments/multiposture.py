import csv
import hashlib
from pathlib import Path
from urllib.request import urlretrieve

import numpy as np

HERE = Path(__file__).resolve().parent
CACHE = HERE.parent / ".cache/ml"
URL = "https://zenodo.org/api/records/14230872/files/data.csv/content"


def load_rows(joints):
    CACHE.mkdir(exist_ok=True, parents=True)
    path = CACHE / "data.csv"
    if not path.exists():
        urlretrieve(URL, path)
    if hashlib.md5(path.read_bytes()).hexdigest() != "7efbc94d653acf32eefecec3ff26d6c6":
        raise ValueError("Unexpected MultiPosture v1 file")
    with path.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    points = np.array([[[float(r[j+"_"+axis]) for axis in "xyz"] for j in joints] for r in rows])
    return rows, points
