"""Checks that the app's pricing logic reproduces the notebook's sample results.

Run with:  python -m pytest
"""

from pathlib import Path

import pandas as pd
import pytest

import pricing

SAMPLE = Path(__file__).resolve().parent.parent / "sample_data"


@pytest.fixture
def data():
    inventory = pricing.clean_inventory(pricing.read_csv(SAMPLE / "inventory.csv", "Inventory file"))
    comparables = pricing.clean_comparables(
        pricing.read_csv(SAMPLE / "comparables.csv", "Comparable listings file")
    )
    return inventory, comparables


@pytest.fixture
def report(data):
    return pricing.build_report(*data).set_index("stock_id")


def test_bmw_is_flagged_with_2500_gap(report):
    bmw = report.loc["B001"]
    assert bmw["status"] == "Review price"
    assert bmw["match_count"] == 5
    assert bmw["comparable_median"] == 41_000
    assert bmw["price_gap"] == 2_500


def test_genesis_is_monitor(report):
    genesis = report.loc["G001"]
    assert genesis["status"] == "Monitor"
    assert genesis["match_count"] == 3
    assert genesis["comparable_median"] == 33_000
    assert genesis["price_gap"] == -100


def test_audi_has_limited_data(report):
    audi = report.loc["A001"]
    assert audi["status"] == "Limited comparison data"
    assert audi["match_count"] == 1
    assert pd.isna(audi["comparable_median"])
    assert pd.isna(audi["price_gap"])


def test_ranking_matches_notebook(report):
    assert list(report.index) == ["B001", "A001", "G001"]
    assert list(report["rank"]) == [1, 2, 3]


def test_matches_for_returns_listings_used(data):
    assert len(pricing.matches_for("B001", *data)) == 5
    assert list(pricing.matches_for("A001", *data)["asking_price"]) == [30_000]


def test_explanations_mention_key_facts(report):
    assert "$2,500 above" in pricing.explain(report.loc["B001"])
    assert "fewer than 60 days" in pricing.explain(report.loc["G001"])
    assert "Only 1 comparable listing" in pricing.explain(report.loc["A001"])


def test_tolerances_are_inclusive():
    inv = pricing.clean_inventory(pd.DataFrame([{
        "stock_id": "X", "make": "M", "model": "N", "trim": "T", "year": "2020",
        "mileage": "50000", "asking_price": "20000", "days_on_lot": "60",
    }]))
    comps = pricing.clean_comparables(pd.DataFrame([
        {"make": "M", "model": "N", "trim": "T", "year": "2019", "mileage": "40000", "asking_price": "18000"},
        {"make": "M", "model": "N", "trim": "T", "year": "2021", "mileage": "60000", "asking_price": "18000"},
        {"make": "M", "model": "N", "trim": "T", "year": "2020", "mileage": "50000", "asking_price": "18000"},
        {"make": "M", "model": "N", "trim": "T", "year": "2022", "mileage": "50000", "asking_price": "1000"},
        {"make": "M", "model": "N", "trim": "t", "year": "2020", "mileage": "50000", "asking_price": "1000"},
    ]))
    row = pricing.build_report(inv, comps).iloc[0]
    assert row["match_count"] == 3
    assert row["price_gap"] == 2_000
    assert row["status"] == "Review price"  # exactly 60 days and exactly $2,000


def test_missing_column_error():
    with pytest.raises(pricing.PricingDataError, match="missing required column.*days_on_lot"):
        pricing.clean_inventory(pd.DataFrame({"stock_id": ["X"], "make": ["M"], "model": ["N"],
                                              "trim": ["T"], "year": ["2020"], "mileage": ["1"],
                                              "asking_price": ["1"]}))


def test_bad_number_error_names_row():
    csv = b"make,model,trim,year,mileage,asking_price\nM,N,T,2020,lots,100\n"
    df = pricing.read_csv(csv, "Comparable listings file")
    with pytest.raises(pricing.PricingDataError, match="'mileage'.*row\\(s\\) 2"):
        pricing.clean_comparables(df)


def test_empty_and_binary_files():
    with pytest.raises(pricing.PricingDataError, match="empty"):
        pricing.read_csv(b"", "Inventory file")
    with pytest.raises(pricing.PricingDataError, match="not readable text"):
        pricing.read_csv(b"\xff\xfe\x00\x81\x8d", "Inventory file")
    with pytest.raises(pricing.PricingDataError, match="no rows"):
        pricing.clean_inventory(pricing.read_csv(",".join(pricing.INVENTORY_COLUMNS).encode(), "Inventory file"))


def test_duplicate_stock_id():
    row = {"stock_id": "X", "make": "M", "model": "N", "trim": "T", "year": "2020",
           "mileage": "1", "asking_price": "1", "days_on_lot": "1"}
    with pytest.raises(pricing.PricingDataError, match="unique"):
        pricing.clean_inventory(pd.DataFrame([row, row]))


def test_dollar_formatted_prices_accepted():
    csv = b"make,model,trim,year,mileage,asking_price\nM,N,T,2020,\"41,000\",\"$39,500\"\n"
    df = pricing.clean_comparables(pricing.read_csv(csv, "Comparable listings file"))
    assert df.loc[0, "asking_price"] == 39_500
    assert df.loc[0, "mileage"] == 41_000
