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

Open the [two-bedroom example](http://127.0.0.1:5055/example#estimator). It shows a 1,200-square-foot condo in ZIP 02127. Change the living area or bathroom count and select **Estimate price** to compare.

The starting estimate multiplies living area by the median sale price per square foot for the selected ZIP. A gradient boosting model then adjusts the estimate using the condo features and the local sales data. The result shows the dollar adjustment and the number of sales in the ZIP. The first estimate trains the model using 9,818 historical sales for the running session. The map displays the team’s original archived estimates.

## Compare the models

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m model
```

Mean absolute error is the average size of a pricing error in dollars. Lower is better.

| Method | July–December 2016 model selection | 2017 historical evaluation |
| --- | ---: | ---: |
| Original gradient boosting | $94,472 | $111,118 |
| ZIP median price per square foot × living area | $93,119 | $101,625 |
| ZIP estimate with a learned adjustment | **$81,659** | **$97,015** |

The first comparison used 3,712 earlier listings for training and 1,841 later listings to choose the method. The second comparison refit on all 5,553 pre-2017 listings and evaluated 4,265 listings from 2017. The 2017 scores for the two older methods were already known. The adjusted method was selected using the 2016 results.

During training, each sale’s ZIP reference comes from four folds that exclude that sale. The adjustment learns the ratio between the sale price and that reference estimate. The archived price-per-square-foot field is excluded because it incorporates the sale price. The evaluation splits by listing date. Some earlier listings may have closed after the cutoff.

## Original project

The [2019 notebook](docs/history/2019-model.ipynb) preserves the original training code for reading, with cell outputs and embedded listing examples removed. The [process book](Process%20Book-Final.pdf) describes the team's goals. The restored app uses current Python packages and SQLite. [Data notes](data/README.md) explain the cleaned exports, field definitions and evaluation split.

The venv, ZIP and RAR bundles from 2019 remain recoverable from [the original revision](https://github.com/JessicaHu03/SSP-Final-Project/tree/e1dd8a5). On the restoration machine, `recovered-originals/` holds local extracted copies of the project archives, including the early Flask and visualization prototypes.
