# Used Car Pricing Review

A Python and pandas tool that helps used-car dealerships decide which vehicles to review for a price change. It compares each vehicle's asking price to similar listings and exports a ranked report.

## Example results

| Vehicle | Comparable listings | Median asking price | Price gap | Status |
| --- | ---: | ---: | ---: | --- |
| BMW M340i | 5 | $41,000 | +$2,500 | Review price |
| Audi A4 S line | 1 | — | — | Limited comparison data |
| Genesis G70 3.3T | 3 | $33,000 | −$100 | Monitor |

The BMW was listed for 62 days at $43,500, so it met the demo's age and price-gap thresholds.

## How it works

- Match listings with the same make, model, and trim, within one model year and 10,000 miles.
- Calculate the median asking price when at least three listings match.
- Flag vehicles listed for at least 60 days and priced at least $2,000 above the comparable median.
- Show flagged cars first and export the results to `pricing_review.csv`.

## Run the notebook

Open [used_car_pricing.ipynb](used_car_pricing.ipynb) in Google Colab and run all cells. The notebook generates both sample CSVs and the final report. It also includes saved outputs for review on GitHub.

## Data and limitations

The sample listings are fictional. The report compares asking prices, which can differ from final sale prices. The thresholds are demo assumptions and the flags are for manual review.
