# Boston Area Condos

Jessica Hu, Annie Li and Bill Zheng built this real estate project as Team 11 in summer 2019. The restored app estimates historical condo sale prices using **a ZIP-code median and gradient-boosted decision trees**. Explore 60 listings from 2017 on a map, filter the price chart by bedroom count, or create a local account to save listings.

## Technology stack

| Part of the app | Technology | What it does |
| --- | --- | --- |
| Web app | Python 3.13, Flask, Jinja templates | Handles the estimate form, renders listing pages, and serves listing data to the browser. |
| Price estimator | scikit-learn, NumPy | Trains the decision trees and calculates a price adjustment for each condo. |
| Charts and map | JavaScript, D3.js, Leaflet | D3 links the bedroom-count chart to the price scatterplot. Leaflet displays the listings over local GeoJSON county boundaries. |
| Storage | CSV files, SQLite | CSV files hold the historical sales and map listings. SQLite stores local accounts and favorites. |

## How the estimator works

1. **Start with comparable sales.** For the selected ZIP code, calculate the median sale price per square foot. Multiply that median by the condo’s living area to get a starting estimate.
2. **Learn the adjustment.** A scikit-learn `GradientBoostingRegressor` fits 140 shallow decision trees in sequence. It learns how much condos sell above or below their starting estimate using living area, bedrooms, bathrooms, age, garage spaces, lot size, listing month, and the ZIP’s price per square foot and sale count.
3. **Calculate the sale price.** The trees predict the logarithm of the sale-price-to-starting-estimate ratio. The app converts that prediction into a multiplier and applies it to the starting estimate. It shows the result alongside the dollar adjustment and the number of sales in the ZIP.

On the first estimate, the app trains on 9,818 sales with listing dates from 2012 through 2017. It reuses the fitted model while the server is running. The map shows the predictions saved by the original team. [Estimator code](model.py) · [Data notes](data/README.md)

## Run on your computer

Use Python 3.13. From this folder, run the following commands in Terminal on macOS or Linux.

```sh
python3.13 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python routes.py
```

Open [the local app](http://127.0.0.1:5055). Press Control-C in Terminal to stop it. For subsequent visits, run the last command. Accounts and favorites live in `instance/condos.sqlite3`. The included county map and charts work offline after installation. The optional street map loads online tiles when selected.

## Try the historical estimator

Open the [two-bedroom example](http://127.0.0.1:5055/example#estimator). It shows a 1,200-square-foot condo in ZIP 02127. Change the living area or bathroom count and select **Estimate price** to compare.

## Compare the models

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m model
```

Mean absolute error is the average size of a pricing error in dollars. Lower is better.

| Method | July–December 2016 model selection | 2017 historical evaluation |
| --- | ---: | ---: |
| Direct gradient boosting on sale price (log scale) | $94,472 | $111,118 |
| ZIP median price per square foot × living area | $93,119 | $101,625 |
| ZIP estimate with a learned adjustment | **$81,659** | **$97,015** |

The first comparison used 3,712 earlier listings for training and 1,841 later listings to choose the method. The second comparison refit on all 5,553 pre-2017 listings and evaluated 4,265 listings from 2017. The 2017 scores for the two older methods were already known. The adjusted method was selected using the 2016 results.

During training, sales are split into five groups. Each sale’s ZIP reference is calculated from the other four, so its own price cannot influence its starting estimate. The archived price-per-square-foot field is excluded because it incorporates the sale price. The evaluation splits by listing date. Some earlier listings may have closed after the cutoff.

## Original project

In 2019, the team used pandas in a Jupyter notebook to prepare the listings and encode each ZIP code as a separate indicator column. The team trained scikit-learn random forest and gradient boosting regressors, evaluated them with a random 70/30 train/test split, and used gradient boosting to generate the archived listing predictions. The original Flask app used SQLAlchemy with PostgreSQL, D3.js for charts, and Leaflet for the map. The archived notebook preserves the training code with cell outputs and embedded listing examples removed. [2019 notebook](docs/history/2019-model.ipynb) · [Team process book](Process%20Book-Final.pdf)

The venv, ZIP and RAR bundles from 2019 remain recoverable from [the original revision](https://github.com/JessicaHu03/SSP-Final-Project/tree/e1dd8a5). On the restoration machine, `recovered-originals/` holds local extracted copies of the project archives, including the early Flask and visualization prototypes.
