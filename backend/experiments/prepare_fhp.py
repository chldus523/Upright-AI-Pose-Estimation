"""Separate seated study CVA from non-clinical side-view image proxies."""
import csv
import json
import math
from urllib.request import urlretrieve
from urllib.parse import quote

if __package__:
    from .multiposture import CACHE
else:
    from multiposture import CACHE

ROOT = CACHE / "fhp"


def write(name, rows):
    with (ROOT/name).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def sitting():
    import pyreadstat
    columns = ["Sitting_Evaluator1", "Sitting_Evaluator2"]
    data, _ = pyreadstat.read_sav(str(ROOT/"study.sav"), usecols=columns, output_format="dict")
    rows = [dict(row=i, cva1=a, cva2=b, cva_mean=(a+b)/2, disagreement=abs(a-b))
            for i,(a,b) in enumerate(zip(*(data[k] for k in columns)),1)]
    write("seated_cva.csv", rows)
    print(len(rows), "study rows")


def candidates(filename, split):
    data = json.loads((ROOT/filename).read_bytes())
    images = {i["id"]:i for i in data["images"]}
    for a in data["annotations"]:
        image = images[a["image_id"]]
        if image["license"] != 4 or a["num_keypoints"] < 6:
            continue
        k = a["keypoints"]
        for side in (0, 1):
            ear, shoulder, hip, knee, ankle = [k[i*3:i*3+3] for i in range(3+side,17,2)
                                               if i-side in (3,5,11,13,15)]
            if min(p[2] for p in (ear,shoulder,hip,knee)) < 2:
                continue
            if k[(4-side)*3+2] == 2 or k[2] != 2:
                continue
            height = hip[1]-shoulder[1]
            dx, dy = knee[0]-hip[0], knee[1]-hip[1]
            if height < 55 or abs(dx) < height*.45 or abs(dy) > abs(dx)*.65:
                continue
            if ankle[2] == 2 and (ankle[1]-knee[1] < .4*height or abs(ankle[0]-knee[0]) > ankle[1]-knee[1]):
                continue
            if abs(hip[0]-shoulder[0]) > .62*height or (k[0]-ear[0])*dx <= 0:
                continue
            if k[(6-side)*3+2] and abs(k[(6-side)*3]-shoulder[0]) > .45*height:
                continue
            rise = shoulder[1]-ear[1]
            if rise < 10:
                continue
            offset = math.copysign(1,dx)*(ear[0]-shoulder[0])
            yield dict(split=split, image=image["file_name"], annotation=a["id"],
                       url=image["coco_url"].replace("http:", "https:"), source=image["flickr_url"],
                       license="CC BY 2.0", side=("left","right")[side],
                       proxy_deg=round(math.degrees(math.atan2(rise,abs(offset))),2),
                       signed_offset=round(offset/height,4), torso_px=height,
                       bbox=json.dumps(a["bbox"]), keypoints=json.dumps(k))


# Visual review by COCO annotation ID. A context tag is not an FHP diagnosis.
REVIEW = {
    "seated": [445886,190240,487571,191608,235868,469912,456348,185259,2198255,
               489353,1290849,1250324,1257590,184857,1321926,210463,221821],
    "looking_down": [1739027,1280341,1237861,448928,195203,479373,513864,450081,
                     226320,1237831],
    "body_lean": [183077,193169,1225044,188853,485162],
}


def reviewed():
    by_id = {int(r["annotation"]):r for r in csv.DictReader((ROOT/"candidates.csv").open())}
    return [dict(by_id[i], context=context, fhp_grade="", label_type="ear_shoulder_proxy")
            for context, ids in REVIEW.items() for i in ids]


def fetch_sources():
    ROOT.mkdir(exist_ok=True, parents=True)
    for name, url in {
        "study.sav": "https://zenodo.org/api/records/17550555/files/" +
                     quote("Database_Forward Head Posture and Neck Pain.sav") + "/content",
        "kp.json": "https://huggingface.co/datasets/merve/coco/resolve/main/annotations/person_keypoints_val2017.json",
        "train.json": "https://huggingface.co/datasets/merve/coco/resolve/main/annotations/person_keypoints_train2017.json",
    }.items():
        path = ROOT / name
        if not path.exists():
            tmp = path.with_suffix(".part")
            urlretrieve(url, tmp)
            tmp.replace(path)


if __name__ == "__main__":
    fetch_sources()
    sitting()
    records = sorted([*candidates("kp.json","val"), *candidates("train.json","train")],
                     key=lambda r:-r["torso_px"])
    write("candidates.csv",records)
    print(len(records),len(set(r["image"] for r in records)))

    write("reviewed.csv", reviewed())
