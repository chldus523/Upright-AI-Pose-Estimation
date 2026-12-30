"""Prepare and validate a human-review CSV for FHP rule evaluation.

This tool never assigns labels. Reviewers fill `review_label` from the image
and may use `review_note` for ambiguity. Source URLs and license metadata stay
in the output so image-use conditions remain traceable.
"""
import argparse
import csv
from pathlib import Path

LABELS = ("forward_head", "head_down", "head_turn", "trunk_lean", "normal", "uncertain")
REVIEW_FIELDS = ("review_label", "reviewer_id", "review_note")


def prepare(source: Path, output: Path):
    with source.open(newline="", encoding="utf-8") as src:
        reader = csv.DictReader(src)
        if not reader.fieldnames:
            raise ValueError("source CSV needs a header")
        fields = list(reader.fieldnames)
        rows = list(reader)
    for field in REVIEW_FIELDS:
        if field not in fields:
            fields.append(field)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return len(rows)


def validate(path: Path):
    with path.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    errors = [(i, row.get("review_label", "")) for i, row in enumerate(rows, 2)
              if row.get("review_label", "") not in ("", *LABELS)]
    if errors:
        raise ValueError("invalid review labels at rows " + ", ".join(str(i) for i, _ in errors))
    counts = {label: sum(row.get("review_label") == label for row in rows) for label in LABELS}
    counts["unreviewed"] = sum(not row.get("review_label") for row in rows)
    return len(rows), counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init", help="copy source rows and add empty reviewer fields")
    init.add_argument("source", type=Path)
    init.add_argument("output", type=Path)
    check = sub.add_parser("validate", help="check labels and report counts")
    check.add_argument("csv", type=Path)
    args = parser.parse_args()
    if args.command == "init":
        print(f"prepared {prepare(args.source, args.output)} rows at {args.output}")
    else:
        total, counts = validate(args.csv)
        print(f"rows={total}")
        for label, count in counts.items():
            print(f"{label}={count}")


if __name__ == "__main__":
    main()
