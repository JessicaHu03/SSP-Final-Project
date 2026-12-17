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
VALIDATION_START = date(2016, 7, 1)
TEST_START = date(2017, 1, 1)
# Selected on July–December 2016; python -m model reproduces that comparison.
DEFAULT_METHOD = "residual_boosting"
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


@dataclass
class ZipMarket:
    by_zip: dict
    overall_rate: float

    @classmethod
    def fit(cls, sales):
        prices_per_sqft = defaultdict(list)
        for sale in sales:
            prices_per_sqft[sale.features[0]].append(sale.price / sale.features[SQFT_INDEX])
        by_zip = {code: (median(prices), len(prices)) for code, prices in prices_per_sqft.items()}
        overall = median(price for prices in prices_per_sqft.values() for price in prices)
        return cls(by_zip, overall)

    def reference(self, features):
        return self.by_zip.get(features[0], (self.overall_rate, 0))


def out_of_fold_references(sales):
    """Return each sale's (comparable rate, count) from the other four folds."""
    references = [None] * len(sales)
    folds = KFold(n_splits=5, shuffle=True, random_state=11)
    for train, held_out in folds.split(sales):
        market = ZipMarket.fit(sales[i] for i in train)
        for i in held_out:
            references[i] = market.reference(sales[i].features)
    return references


def _adjustment_inputs(features, references):
    # The rate and count summarize *other* sales used for the local baseline.
    return [(*row[1:], rate, count) for row, (rate, count) in zip(features, references, strict=True)]


def _baseline_prices(features, references):
    return np.array([
        row[SQFT_INDEX] * rate for row, (rate, _) in zip(features, references, strict=True)
    ])


def fit_residual_model(sales):
    references = out_of_fold_references(sales)
    features = [sale.features for sale in sales]
    baseline = _baseline_prices(features, references)
    log_ratio = np.log(np.array([sale.price for sale in sales]) / baseline)
    return GradientBoostingRegressor(
        n_estimators=140, learning_rate=0.04, max_depth=2, min_samples_leaf=20, random_state=11,
    ).fit(_adjustment_inputs(features, references), log_ratio)


def _adjusted_prices(estimator, features, references):
    log_ratio = estimator.predict(_adjustment_inputs(features, references))
    return _baseline_prices(features, references) * np.exp(log_ratio)


@dataclass(frozen=True)
class PriceBreakdown:
    baseline: float
    estimate: float
    adjustment: float
    comparable_count: int
    method: str


@cache
def _demo_models():
    sales = load_sales()
    return ZipMarket.fit(sales), fit_residual_model(sales)


def predict_breakdown(form_mapping):
    features = parse_features(form_mapping)
    if features[0] not in available_zips():
        raise ValueError("Select a ZIP code covered by the historical sales.")
    market, residual = _demo_models()
    reference = market.reference(features)
    rate, count = reference
    baseline = rate * features[SQFT_INDEX]
    estimate = float(_adjusted_prices(residual, [features], [reference])[0])
    return PriceBreakdown(baseline, estimate, estimate - baseline, count, DEFAULT_METHOD)


def predict_price(form_mapping):
    return predict_breakdown(form_mapping).estimate


@dataclass(frozen=True)
class Evaluation:
    train_count: int
    test_count: int
    model_mae: float
    baseline_mae: float
    residual_mae: float

    @property
    def best_method(self):
        scores = {
            "zip_baseline": self.baseline_mae,
            "residual_boosting": self.residual_mae,
            "original_boosting": self.model_mae,
        }
        return min(scores, key=scores.get)


def evaluate(sales, cutoff=TEST_START):
    """Fit all three methods on earlier listings and evaluate on later ones."""
    train = [sale for sale in sales if sale.listed < cutoff]
    test = [sale for sale in sales if sale.listed >= cutoff]
    features = [sale.features for sale in test]
    market = ZipMarket.fit(train)
    references = [market.reference(row) for row in features]
    baseline = _baseline_prices(features, references)
    adjusted = _adjusted_prices(fit_residual_model(train), features, references)
    predictions = fit_model(train).predict(np.array(features, dtype=object))
    actual = [sale.price for sale in test]
    return Evaluation(
        len(train), len(test), mean_absolute_error(actual, predictions),
        mean_absolute_error(actual, baseline), mean_absolute_error(actual, adjusted),
    )


def validate_methods(sales):
    before_holdout = [sale for sale in sales if sale.listed < TEST_START]
    return evaluate(before_holdout, cutoff=VALIDATION_START)


def _print_scores(label, result):
    print(f"{label}: {result.train_count:,} training, {result.test_count:,} evaluation listings")
    print(f"Original gradient boosting MAE: ${result.model_mae:,.2f}")
    print(f"ZIP median price per square foot MAE: ${result.baseline_mae:,.2f}")
    print(f"ZIP baseline with learned adjustment MAE: ${result.residual_mae:,.2f}")


if __name__ == "__main__":
    sales = load_sales()
    validation = validate_methods(sales)
    _print_scores(f"Selection by listing date, July–December {VALIDATION_START.year}", validation)
    print(f"Selected by validation MAE: {validation.best_method}")
    _print_scores(f"Historical holdout by listing date, from {TEST_START}", evaluate(sales))
