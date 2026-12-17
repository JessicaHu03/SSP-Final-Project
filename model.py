"""Train the historical condominium estimator or score it with python -m model."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from functools import cache
import math
from pathlib import Path
from statistics import median

import numpy as np
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error
from sklearn.model_selection import KFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import TargetEncoder


DATA_DIR = Path(__file__).resolve().parent / "data"
TEST_START = date(2017, 1, 1)
# Bounds allow studios, shared condo parcels and historic buildings. Stepped
# fields reject fractional counts, while the two area fields allow decimals.
NUMERIC_FIELDS = {
    "beds": ("Bedrooms", 0, 10, 1),
    "garage": ("Garage spaces", 0, 10, 1),
    "lotsize": ("Lot size", 0, 100_000_000, None),
    "listmonth": ("Listing month", 1, 12, 1),
    "baths": ("Bathrooms", 0.5, 10, 0.5),
    "age": ("Age", 0, 400, 1),
    "sqft": ("Living area", 1, 10_000, None),
}
FEATURES = ("zip", *NUMERIC_FIELDS)
SQFT_INDEX = FEATURES.index("sqft")


def parse_features(values):
    zip_code = str(values.get("zip", "")).strip()
    if len(zip_code) != 5 or not zip_code.isascii() or not zip_code.isdigit():
        raise ValueError("ZIP code must contain five digits.")
    features = [zip_code]
    for key, (label, low, high, step) in NUMERIC_FIELDS.items():
        try:
            value = float(values.get(key, ""))
        except (OverflowError, TypeError, ValueError):
            raise ValueError(f"{label} must be a number.") from None
        if not math.isfinite(value) or not low <= value <= high:
            raise ValueError(f"{label} must be between {low:,} and {high:,}.")
        if step and not (value / step).is_integer():
            unit = "whole numbers" if step == 1 else "increments of 0.5"
            raise ValueError(f"{label} must use {unit}.")
        features.append(value)
    return tuple(features)


@dataclass(frozen=True)
class Sale:
    listed: date
    features: tuple
    price: float


@cache
def load_sales():
    with (DATA_DIR / "training.csv").open(newline="") as source:
        return tuple(
            Sale(date.fromisoformat(row["list_date"]), parse_features(row), float(row["sold_price"]))
            for row in csv.DictReader(source)
        )


@cache
def available_zips():
    return tuple(sorted({sale.features[0] for sale in load_sales()}))


def fit_model(sales):
    # Out-of-fold encoding prevents a training sale from setting its own ZIP
    # mean. An unseen ZIP at inference receives the overall training mean.
    folds = KFold(n_splits=5, shuffle=True, random_state=11)
    zip_encoder = TargetEncoder(target_type="continuous", cv=folds)
    encode = ColumnTransformer([("zip", zip_encoder, [0])], remainder="passthrough")
    regression = GradientBoostingRegressor(
        n_estimators=200, learning_rate=0.05, min_samples_leaf=8, random_state=11,
    )
    estimator = TransformedTargetRegressor(
        regressor=make_pipeline(encode, regression), func=np.log, inverse_func=np.exp,
    )
    inputs = np.array([sale.features for sale in sales], dtype=object)
    return estimator.fit(inputs, [sale.price for sale in sales])


@cache
def _demo_model():
    return fit_model(load_sales())


def predict_price(form_mapping):
    features = parse_features(form_mapping)
    if features[0] not in available_zips():
        raise ValueError("Select a ZIP code covered by the historical sales.")
    return float(_demo_model().predict(np.array([features], dtype=object))[0])


@dataclass(frozen=True)
class Evaluation:
    train_count: int
    test_count: int
    model_mae: float
    baseline_mae: float


def evaluate(sales, cutoff=TEST_START):
    """Compare against earlier median sale price per square foot by ZIP."""
    train = [sale for sale in sales if sale.listed < cutoff]
    test = [sale for sale in sales if sale.listed >= cutoff]
    prices_per_sqft = defaultdict(list)
    for sale in train:
        prices_per_sqft[sale.features[0]].append(sale.price / sale.features[SQFT_INDEX])
    zip_medians = {code: median(prices) for code, prices in prices_per_sqft.items()}
    overall = median(price for prices in prices_per_sqft.values() for price in prices)
    baseline = [
        zip_medians.get(sale.features[0], overall) * sale.features[SQFT_INDEX]
        for sale in test
    ]
    inputs = np.array([sale.features for sale in test], dtype=object)
    predictions = fit_model(train).predict(inputs)
    actual = [sale.price for sale in test]
    return Evaluation(
        len(train), len(test), mean_absolute_error(actual, predictions),
        mean_absolute_error(actual, baseline),
    )


if __name__ == "__main__":
    result = evaluate(load_sales())
    print(f"Split by listing date, first holdout day {TEST_START}")
    print(f"Earlier listings for training: {result.train_count:,}")
    print(f"Later listings for evaluation: {result.test_count:,}")
    print(f"Gradient boosting MAE: ${result.model_mae:,.2f}")
    print(f"ZIP median price per square foot baseline MAE: ${result.baseline_mae:,.2f}")
