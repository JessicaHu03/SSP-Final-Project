import csv
from datetime import date
import math
from pathlib import Path
import unittest

import model


SAMPLE = {
    "zip": "02127", "beds": "2", "garage": "1", "lotsize": "0",
    "listmonth": "6", "baths": "1.5", "age": "80", "sqft": "1200",
}


class PredictionTests(unittest.TestCase):
    def test_supported_zip_and_condo_size_affect_historical_estimate(self):
        zips = model.available_zips()
        self.assertIn("02127", zips)
        self.assertTrue(all(len(code) == 5 and code.isdigit() for code in zips))
        studio = model.predict_price(dict(SAMPLE, beds="0", sqft="450", garage="0"))
        larger = model.predict_price(SAMPLE)
        self.assertGreater(studio, 0)
        self.assertTrue(math.isfinite(larger))
        self.assertGreater(larger, studio)

    def test_invalid_fields_return_errors_that_identify_the_field(self):
        cases = [
            ("zip", "99999", "ZIP"), ("beds", "1.4", "Bedrooms"),
            ("sqft", "0", "Living area"), ("age", "nan", "Age"),
            ("lotsize", "1e100", "Lot size"), ("listmonth", "13", "Listing month"),
            ("garage", "", "Garage"), ("baths", "none", "Bathrooms"),
        ]
        for field, value, label in cases:
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, label):
                model.predict_price(dict(SAMPLE, **{field: value}))

    def test_temporal_baseline_uses_earlier_sales_and_falls_back_for_new_zip(self):
        def sale(zip_code, price, listed):
            inputs = model.parse_features(dict(SAMPLE, zip=zip_code, sqft="1000"))
            return model.Sale(date.fromisoformat(listed), inputs, price)

        earlier = [sale("02127", 200_000, "2016-12-31")] * 6
        earlier += [sale("02130", 400_000, "2016-12-31")] * 5
        later = [
            sale("02130", 500_000, "2017-01-01"),
            sale("02129", 250_000, "2017-02-01"),
        ]
        result = model.evaluate(later + earlier, date(2017, 1, 1))
        self.assertEqual((result.train_count, result.test_count), (11, 2))
        self.assertEqual(result.baseline_mae, 75_000)
        self.assertTrue(math.isfinite(result.model_mae))

    def test_exported_training_data_only_contains_presale_fields_and_target(self):
        training_path = Path(__file__).resolve().parents[1] / "data" / "training.csv"
        with training_path.open(newline="") as source:
            reader = csv.DictReader(source)
            self.assertEqual(set(reader.fieldnames), set(SAMPLE) | {"list_date", "sold_price"})
            self.assertGreater(sum(1 for _ in reader), 9000)
