# Boston Area Condos

Jessica Hu, Annie Li and Bill Zheng built this real estate project as Team 11 in summer 2019. Explore 60 historical condo listings on a map, select a bedroom count to filter the price chart, and try a sale-price estimate. You can create a local account to save listings.

## Run on your computer

Use Python 3.13. From this folder, run the following commands in Terminal on macOS or Linux.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python routes.py
```

Open [the local app](http://127.0.0.1:5055). Press Control-C in Terminal to stop it. For subsequent visits, run the last command. Accounts and favorites live in `instance/condos.sqlite3`. The included county map and charts work offline after installation. The optional street map loads online tiles when selected.

## Try the historical estimator

Choose ZIP **02127**, 2 bedrooms, 1.5 bathrooms, 1,200 square feet of living area, a lot size of 0, one garage space, a building age of 80 years, and June as the listing month. The first estimate trains the model for the running session. The estimates on the map are the team's saved 2017 listing predictions. New estimates use a gradient boosting model retrained on 9,818 historical sales.

## Compare improvements

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m model
```

The evaluation fits 5,553 listings dated before January 1, 2017 and measures dollar error on 4,265 later listings. The available date is the listing date. Some sales may have closed after the cutoff.

| Method | Mean absolute error on later listings |
| --- | ---: |
| Living area × earlier median sale price per square foot in the ZIP | $101,625 |
| Gradient boosting on eight features available at listing | $111,118 |

A first experiment is to predict the **difference from the ZIP estimate** using age, bathrooms and garage spaces. Use a separate earlier time window for choosing model settings, then compare dollar error on untouched later sales. The archived price per square foot incorporates sale prices and would give the predictor information a seller did not yet have.

## Original project

The [2019 notebook](docs/history/2019-model.ipynb) preserves the original training code for reading, with cell outputs and embedded listing examples removed. The [process book](Process%20Book-Final.pdf) describes the team's goals. The restored app uses current Python packages and SQLite. [Data notes](data/README.md) explain the cleaned exports, field definitions and evaluation split.

The venv, ZIP and RAR bundles from 2019 remain recoverable from [the original revision](https://github.com/JessicaHu03/SSP-Final-Project/tree/e1dd8a5). On the restoration machine, `recovered-originals/` holds local extracted copies of the project archives, including the early Flask and visualization prototypes.
