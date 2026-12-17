# Historical condominium data

`training.csv` contains 9,818 sales from the team's 9,967-row
`midterm_training_data.csv`. Listing dates run from May 6, 2012 through
November 1, 2017. The 377 ZIP codes retain their leading zeroes.

The estimator takes ZIP code, bedrooms, garage spaces, lot size (square feet),
listing month, bathrooms, building age (years) and living area (square feet).
Sold price is the response in historical US dollars. Listing date determines
which side of the evaluation cutoff a sale belongs to. The original training
CSV supplies no closing date, so a sale listed before the cutoff could have
closed after it.

The export removes 110 duplicate listing IDs, 10 rows outside the supported
age or bathroom ranges, one sale below $10,000 and 28 rows with lot sizes of
999,999, 9,999,999 or 99,999,999 square feet. The repeated-nine values are
treated as suspected placeholders. A recorded zero lot size is retained.
ZIP codes come from each row's active ZIP indicator.

`condos.csv` contains the 60 examples from `team11_final.csv`. The entries
were listed between November 1 and December 1, 2017. Asking price, predicted
price and price per square foot are the values saved by the original team.
The archived price per square foot can differ from asking price divided by
living area. The restored estimator uses the eight inputs listed above.

To reproduce both exports from the extracted archive, run the following
command from the repository root with the project environment active.

```sh
python -m data.prepare recovered-originals/team11_final_pt2/static/data
```

Run `python -m model` for the July–December 2016 method comparison and the
2017 evaluation, both scored in dollars of mean absolute error. The baseline multiplies a condo's area by its ZIP's
median sale price per square foot from the training period. A ZIP first seen
in the holdout uses the overall training median.
