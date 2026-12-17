"""Rebuild the compact data files from the extracted 2019 project."""

import argparse
import csv
from collections import Counter
from datetime import date
import math
from pathlib import Path

from model import DATA_DIR, FEATURES, parse_features


DEMO_COLUMNS = (
    "mlsnum", "display_y", "display_x", "list_price", "predicted_price",
    "beds", "baths", "sqft", "ppsf",
)


def export_training(source_dir):
    cleaned = []
    seen_ids = set()
    excluded = Counter()
    with (source_dir / "midterm_training_data.csv").open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        zip_flags = [key for key in reader.fieldnames if key.startswith("ZIP_")]
        for row in reader:
            listing_id = row["MLSNUM"]
            if listing_id in seen_ids:
                excluded["duplicate listing ID"] += 1
                continue
            seen_ids.add(listing_id)
            selected = [key[4:] for key in zip_flags if row[key] == "1"]
            if len(selected) != 1 or row["PROPTYPE"] != "CC":
                excluded["ambiguous ZIP or property type"] += 1
                continue
            values = {key: row[key.upper()] for key in FEATURES if key != "zip"}
            values["zip"] = selected[0]
            try:
                listed = date.fromisoformat(row["LISTDATE"])
                features = parse_features(values)
                price = float(row["SOLDPRICE"])
            except ValueError:
                excluded["invalid feature or listing date"] += 1
                continue
            if listed.month != float(values["listmonth"]):
                excluded["inconsistent listing month"] += 1
                continue
            if not math.isfinite(price) or price < 10_000:
                excluded["missing or sub-$10,000 sale price"] += 1
                continue
            if float(values["lotsize"]) in (999_999, 9_999_999, 99_999_999):
                excluded["repeated-nine lot size"] += 1
                continue
            # Compact decimal formatting retains cents and area measurements.
            clean_values = [features[0], *(format(v, ".15g") for v in features[1:])]
            cleaned.append([listed.isoformat(), *clean_values, format(price, ".15g")])

    with (DATA_DIR / "training.csv").open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("list_date", *FEATURES, "sold_price"))
        writer.writerows(sorted(cleaned))
    print(f"Wrote {len(cleaned):,} training sales. Exclusions: {dict(excluded)}")


def export_listings(source_dir):
    with (source_dir / "team11_final.csv").open(newline="", encoding="utf-8-sig") as f:
        listings = []
        for row in csv.DictReader(f):
            values = {key: row[key] for key in DEMO_COLUMNS}
            if not all(math.isfinite(float(v)) for v in values.values()):
                raise ValueError("A map listing has a nonfinite numeric field.")
            listing_id = float(values["mlsnum"])
            if not listing_id.is_integer():
                raise ValueError("A map listing ID is not a whole number.")
            values["mlsnum"] = int(listing_id)
            listings.append(values)
    with (DATA_DIR / "condos.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, DEMO_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(listings)
    print(f"Wrote {len(listings)} archival map listings.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path, help="Directory containing the two archived CSVs")
    args = parser.parse_args()
    export_training(args.source_dir)
    export_listings(args.source_dir)
