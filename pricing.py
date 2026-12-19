"""Pricing logic for the Used Car Pricing Review app.

This file holds every pricing rule. The Streamlit interface lives in app.py
and only calls the functions below, so you can change a rule here without
touching the interface.

The rules come from used_car_pricing.ipynb:

* A comparable listing matches a car when make, model and trim are the same,
  the year is within YEAR_TOLERANCE and the mileage is within
  MILEAGE_TOLERANCE.
* The comparable median is calculated only when at least MIN_MATCHES
  listings match.
* A car is flagged "Review price" when it has been on the lot for at least
  REVIEW_DAYS days and its asking price is at least REVIEW_GAP dollars above
  the comparable median.
"""

from __future__ import annotations

import io

import pandas as pd

# ---------------------------------------------------------------------------
# Pricing rules: edit these numbers to change how cars are matched and flagged.
# ---------------------------------------------------------------------------
YEAR_TOLERANCE = 1  # model years either side of the car's year
MILEAGE_TOLERANCE = 10_000  # miles either side of the car's mileage
MIN_MATCHES = 3  # listings needed before a median is calculated
REVIEW_DAYS = 60  # days on the lot before a car can be flagged
REVIEW_GAP = 2_000  # dollars above the median before a car can be flagged

# Status labels shown in the report.
STATUS_REVIEW = "Review price"
STATUS_LIMITED = "Limited comparison data"
STATUS_MONITOR = "Monitor"

# ---------------------------------------------------------------------------
# Expected CSV columns.
# ---------------------------------------------------------------------------
MATCH_COLUMNS = ["make", "model", "trim"]
INVENTORY_COLUMNS = [
    "stock_id",
    "make",
    "model",
    "trim",
    "year",
    "mileage",
    "asking_price",
    "days_on_lot",
]
COMPARABLE_COLUMNS = ["make", "model", "trim", "year", "mileage", "asking_price"]

# Numeric columns and the smallest value each one may hold.
_NUMERIC_MINIMUMS = {
    "year": 1900,
    "mileage": 0,
    "asking_price": 1,
    "days_on_lot": 0,
}
_WHOLE_NUMBER_COLUMNS = {"year", "days_on_lot"}

# Columns of the ranked report, in display order.
REPORT_COLUMNS = [
    "rank",
    "stock_id",
    "vehicle",
    "year",
    "mileage",
    "asking_price",
    "days_on_lot",
    "match_count",
    "comparable_median",
    "price_gap",
    "status",
]


class PricingDataError(ValueError):
    """Raised when an uploaded file cannot be used. The message is user-facing."""


# ---------------------------------------------------------------------------
# Loading and validating data
# ---------------------------------------------------------------------------
def read_csv(source, label: str) -> pd.DataFrame:
    """Read a CSV from a path, bytes or a file-like object (such as an upload).

    ``label`` names the file in error messages, e.g. "Inventory file".
    """
    try:
        if hasattr(source, "getvalue"):
            source = source.getvalue()
        if isinstance(source, bytes):
            try:
                text = source.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise PricingDataError(
                    f"{label}: the file is not readable text. "
                    "Save it as a CSV (comma-separated values) file and upload it again."
                ) from None
            source = io.StringIO(text)
        return pd.read_csv(source, dtype=str, skipinitialspace=True)
    except PricingDataError:
        raise
    except pd.errors.EmptyDataError:
        raise PricingDataError(f"{label}: the file is empty.") from None
    except pd.errors.ParserError as exc:
        raise PricingDataError(
            f"{label}: the file could not be read as a CSV. "
            f"Check that every row has the same number of commas. Details: {exc}"
        ) from None


def _clean(df: pd.DataFrame, required: list[str], label: str) -> pd.DataFrame:
    """Check columns and values, and return a copy with numeric columns converted."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    missing = [c for c in required if c not in df.columns]
    if missing:
        found = ", ".join(df.columns) if len(df.columns) else "none"
        raise PricingDataError(
            f"{label}: missing required column(s): {', '.join(missing)}. "
            f"Expected columns: {', '.join(required)}. Found: {found}."
        )

    df = df[required]
    # Drop rows that are completely blank (common at the end of spreadsheets).
    df = df.dropna(how="all")
    if df.empty:
        raise PricingDataError(f"{label}: the file has column headers but no rows of data.")

    problems: list[str] = []

    def row_numbers(mask: pd.Series) -> str:
        # +2: one for the header row, one because spreadsheets count from 1.
        rows = [str(i + 2) for i in df.index[mask]]
        shown = ", ".join(rows[:10])
        return shown + (f" and {len(rows) - 10} more" if len(rows) > 10 else "")

    for col in required:
        if col in _NUMERIC_MINIMUMS:
            continue
        df[col] = df[col].fillna("").astype(str).str.strip()
        blank = df[col] == ""
        if blank.any():
            problems.append(f"'{col}' is blank on row(s) {row_numbers(blank)}")

    for col, minimum in _NUMERIC_MINIMUMS.items():
        if col not in required:
            continue
        raw = df[col].fillna("").astype(str).str.strip()
        # Accept values typed like "$43,500".
        values = pd.to_numeric(
            raw.str.replace(r"[$,]", "", regex=True), errors="coerce"
        )
        bad = values.isna()
        if bad.any():
            problems.append(
                f"'{col}' must be a number but is blank or not a number on row(s) "
                f"{row_numbers(bad)}"
            )
            continue
        if col in _WHOLE_NUMBER_COLUMNS:
            not_whole = values % 1 != 0
            if not_whole.any():
                problems.append(
                    f"'{col}' must be a whole number on row(s) {row_numbers(not_whole)}"
                )
                continue
        too_small = values < minimum
        if too_small.any():
            problems.append(
                f"'{col}' must be at least {minimum:,} on row(s) {row_numbers(too_small)}"
            )
            continue
        df[col] = values

    if problems:
        raise PricingDataError(
            f"{label}: please fix the following and upload again:\n- "
            + "\n- ".join(problems)
        )

    df["year"] = df["year"].astype(int)
    if "days_on_lot" in df.columns:
        df["days_on_lot"] = df["days_on_lot"].astype(int)
    return df.reset_index(drop=True)


def clean_inventory(df: pd.DataFrame) -> pd.DataFrame:
    """Validate the dealership inventory and return a cleaned copy."""
    df = _clean(df, INVENTORY_COLUMNS, "Inventory file")
    dupes = df["stock_id"][df["stock_id"].duplicated()].unique()
    if len(dupes):
        raise PricingDataError(
            "Inventory file: each stock_id must be unique. Repeated: "
            + ", ".join(dupes[:10])
        )
    return df


def clean_comparables(df: pd.DataFrame) -> pd.DataFrame:
    """Validate the comparable listings and return a cleaned copy."""
    return _clean(df, COMPARABLE_COLUMNS, "Comparable listings file")


# ---------------------------------------------------------------------------
# Pricing rules
# ---------------------------------------------------------------------------
def find_matches(car: pd.Series, comparables: pd.DataFrame) -> pd.DataFrame:
    """Return the comparable listings that match one inventory car."""
    mask = (
        (comparables["make"] == car["make"])
        & (comparables["model"] == car["model"])
        & (comparables["trim"] == car["trim"])
        & comparables["year"].between(
            car["year"] - YEAR_TOLERANCE, car["year"] + YEAR_TOLERANCE
        )
        & comparables["mileage"].between(
            car["mileage"] - MILEAGE_TOLERANCE, car["mileage"] + MILEAGE_TOLERANCE
        )
    )
    return comparables[mask]


def evaluate_car(car: pd.Series, matches: pd.DataFrame) -> dict:
    """Apply the pricing rules to one car and its matching listings."""
    median_price = None
    price_gap = None

    if len(matches) < MIN_MATCHES:
        status = STATUS_LIMITED
    else:
        median_price = float(matches["asking_price"].median())
        price_gap = float(car["asking_price"]) - median_price
        if car["days_on_lot"] >= REVIEW_DAYS and price_gap >= REVIEW_GAP:
            status = STATUS_REVIEW
        else:
            status = STATUS_MONITOR

    return {
        "stock_id": car["stock_id"],
        "vehicle": f"{car['make']} {car['model']} {car['trim']}",
        "year": int(car["year"]),
        "mileage": car["mileage"],
        "asking_price": car["asking_price"],
        "days_on_lot": int(car["days_on_lot"]),
        "match_count": len(matches),
        "comparable_median": median_price,
        "price_gap": price_gap,
        "status": status,
    }


def build_report(inventory: pd.DataFrame, comparables: pd.DataFrame) -> pd.DataFrame:
    """Build the ranked pricing report.

    Expects data already passed through clean_inventory / clean_comparables.
    Cars flagged "Review price" come first; within each group, cars that have
    been on the lot longest come first (the notebook's ordering).
    """
    rows = [evaluate_car(car, find_matches(car, comparables)) for _, car in inventory.iterrows()]
    report = pd.DataFrame(rows)
    report = report.sort_values("days_on_lot", ascending=False, kind="stable")
    report = report.sort_values(
        "status", key=lambda s: s.ne(STATUS_REVIEW), kind="stable"
    )
    report.insert(0, "rank", range(1, len(report) + 1))
    return report[REPORT_COLUMNS].reset_index(drop=True)


def matches_for(stock_id: str, inventory: pd.DataFrame, comparables: pd.DataFrame) -> pd.DataFrame:
    """Return the listings used in the comparison for one stock_id."""
    car = inventory.loc[inventory["stock_id"] == stock_id].iloc[0]
    return find_matches(car, comparables)


def explain(row: pd.Series | dict) -> str:
    """Return a plain-English explanation of one report row's status."""
    count = row["match_count"]
    listings = "listing" if count == 1 else "listings"
    days = row["days_on_lot"]
    price = row["asking_price"]
    criteria = (
        f"same make, model and trim, year within ±{YEAR_TOLERANCE}, "
        f"mileage within ±{MILEAGE_TOLERANCE:,} miles"
    )

    if row["status"] == STATUS_LIMITED:
        return (
            f"Only {count} comparable {listings} matched ({criteria}). "
            f"At least {MIN_MATCHES} are needed for a reliable median, so no price "
            "gap was calculated. Look for more comparable listings, or review the "
            "price by hand."
        )

    median = row["comparable_median"]
    gap = row["price_gap"]
    gap_text = (
        f"${gap:,.0f} above" if gap > 0 else f"${-gap:,.0f} below" if gap < 0 else "equal to"
    )
    base = (
        f"{count} comparable {listings} matched ({criteria}); their median asking "
        f"price is ${median:,.0f}. This car is listed at ${price:,.0f}, "
        f"{gap_text} the median"
        + (" " if gap == 0 else ", ")
        + f"and has been on the lot for {days} days."
    )

    if row["status"] == STATUS_REVIEW:
        return (
            f"{base} It has been on the lot for at least {REVIEW_DAYS} days and is "
            f"priced at least ${REVIEW_GAP:,} above the median, so its price should "
            "be reviewed."
        )

    reasons = []
    if days < REVIEW_DAYS:
        reasons.append(f"it has been on the lot for fewer than {REVIEW_DAYS} days")
    if gap < REVIEW_GAP:
        reasons.append(f"its price is less than ${REVIEW_GAP:,} above the median")
    return f"{base} No action is needed yet because {' and '.join(reasons)}. Keep monitoring it."
