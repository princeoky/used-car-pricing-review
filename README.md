# Used Car Pricing Review

A Streamlit web app that helps a used-car dealership manager decide which vehicles to review for a price change. It compares each car's asking price to similar listings, ranks the inventory, explains each result in plain English, and exports the ranked report as a CSV.

**Explore the code:** [Python pricing logic](pricing.py) · [Streamlit app code](app.py) · [Original notebook](used_car_pricing.ipynb)

**Try the app locally:** Follow the instructions below. The app opens with sample data, so you can explore the results without uploading files.

## Run the app

You need Python 3.10 or later.

```bash
pip install -r requirements.txt
```

```bash
streamlit run app.py
```

Streamlit opens the app in your browser (usually at http://localhost:8501).

## Using the app

1. **Try the sample data.** The app opens with the fictional sample inventory and listings from the notebook.
2. **Upload your own data.** In the sidebar, choose **Upload my CSV files** and upload an inventory CSV and a comparable listings CSV.
3. **Read the ranked report.** Each car shows its asking price, days on the lot, number of matching listings, comparable median asking price, price gap, and status. Cars flagged for a price review come first, then the cars on the lot the longest.
4. **Check one car.** Pick a car under **Car detail** to see the exact listings used in its comparison and an explanation of its status.
5. **Download.** Click **Download ranked report (CSV)** to save `pricing_review.csv`.

### CSV formats

**Inventory CSV** — one row per car on your lot:

| Column | Example |
| --- | --- |
| stock_id | B001 (must be unique) |
| make | BMW |
| model | 3 Series |
| trim | M340i |
| year | 2021 |
| mileage | 41000 |
| asking_price | 43500 |
| days_on_lot | 62 |

**Comparable listings CSV** — similar cars for sale elsewhere: `make, model, trim, year, mileage, asking_price`.

Column names are not case-sensitive, extra columns are ignored, and prices may include `$` and commas (`$43,500`). Make, model and trim must match exactly, including capitalisation; spaces at the start or end of a value are ignored. See [sample_data/](sample_data/) for working examples.

If a file can't be used, the app says which file, which column, and which row numbers (as numbered in a spreadsheet) need fixing — for example a missing column, a blank or non-numeric value, a negative price, or a repeated `stock_id`.

## Pricing rules

- A listing matches a car when the make, model and trim are the same, the year is within ±1 and the mileage is within ±10,000 miles (both limits inclusive).
- The comparable median asking price is calculated only when at least three listings match.
- **Review price**: the car has been on the lot at least 60 days **and** its asking price is at least $2,000 above the median.
- **Limited comparison data**: fewer than three listings matched, so no median or gap is calculated.
- **Monitor**: everything else.

### Changing the rules

All pricing rules live in **[pricing.py](pricing.py)**. The thresholds are named constants at the top of the file:

```python
YEAR_TOLERANCE = 1         # model years either side of the car's year
MILEAGE_TOLERANCE = 10_000 # miles either side of the car's mileage
MIN_MATCHES = 3            # listings needed before a median is calculated
REVIEW_DAYS = 60           # days on the lot before a car can be flagged
REVIEW_GAP = 2_000         # dollars above the median before a car can be flagged
```

Change a number and restart (or refresh) the app. The sidebar and the explanations update automatically. To change *how* cars match or are flagged (for example, matching on more columns), edit `find_matches` or `evaluate_car` in the same file. [app.py](app.py) contains only the interface and doesn't need to change.

## Example results (sample data)

| Vehicle | Comparable listings | Median asking price | Price gap | Status |
| --- | ---: | ---: | ---: | --- |
| BMW M340i | 5 | $41,000 | +$2,500 | Review price |
| Audi A4 S line | 1 | — | — | Limited comparison data |
| Genesis G70 3.3T | 3 | $33,000 | −$100 | Monitor |

The BMW was listed for 62 days at $43,500, so it met the age and price-gap thresholds.

## Project files

| File | Purpose |
| --- | --- |
| `pricing.py` | Pricing rules, CSV validation and explanations |
| `app.py` | Streamlit interface |
| `sample_data/` | Fictional inventory and comparable listings from the notebook |
| `tests/test_pricing.py` | Checks that the sample results match the notebook |
| `used_car_pricing.ipynb` | The original notebook |

To run the checks:

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pytest
```

## Data and limitations

The sample listings are fictional. The report compares asking prices, which can differ from final sale prices. The thresholds are demo assumptions and the flags are for manual review.
