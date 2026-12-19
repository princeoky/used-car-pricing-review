"""Streamlit interface for the Used Car Pricing Review app.

All pricing rules live in pricing.py. This file only loads data, calls
pricing.py and displays the results.

Run with:  streamlit run app.py
"""

from pathlib import Path

import pandas as pd
import streamlit as st

import pricing

SAMPLE_DIR = Path(__file__).parent / "sample_data"
SAMPLE_INVENTORY = SAMPLE_DIR / "inventory.csv"
SAMPLE_COMPARABLES = SAMPLE_DIR / "comparables.csv"

STATUS_ICONS = {
    pricing.STATUS_REVIEW: "🔴",
    pricing.STATUS_LIMITED: "🟡",
    pricing.STATUS_MONITOR: "🟢",
}

st.set_page_config(page_title="Used Car Pricing Review", page_icon="🚗", layout="wide")
st.title("Used Car Pricing Review")
st.caption(
    "Compare each car's asking price to similar listings and see which cars need a price review."
)

# ---------------------------------------------------------------------------
# Sidebar: choose data and show the current rules
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Data")
    source = st.radio(
        "Which data should the app use?",
        ["Sample data (fictional)", "Upload my CSV files"],
    )

    inventory_file = comparables_file = None
    if source == "Upload my CSV files":
        inventory_file = st.file_uploader("Inventory CSV", type=["csv"])
        st.caption("Columns: " + ", ".join(pricing.INVENTORY_COLUMNS))
        comparables_file = st.file_uploader("Comparable listings CSV", type=["csv"])
        st.caption("Columns: " + ", ".join(pricing.COMPARABLE_COLUMNS))

    st.header("Pricing rules")
    st.markdown(
        f"""
- Match make, model and trim exactly
- Year within ±{pricing.YEAR_TOLERANCE}, mileage within ±{pricing.MILEAGE_TOLERANCE:,}
- Median needs at least {pricing.MIN_MATCHES} matches
- **Review price**: on the lot ≥ {pricing.REVIEW_DAYS} days **and** ≥ ${pricing.REVIEW_GAP:,} above the median
"""
    )
    st.caption("To change these rules, edit the numbers at the top of pricing.py.")

# ---------------------------------------------------------------------------
# Load and validate data
# ---------------------------------------------------------------------------
if source == "Upload my CSV files":
    if inventory_file is None or comparables_file is None:
        st.info(
            "Upload both an inventory CSV and a comparable listings CSV in the sidebar, "
            "or switch to the sample data to try the app."
        )
        with st.expander("What should the files look like?"):
            st.write("**Inventory CSV** (one row per car on your lot):")
            st.dataframe(pd.read_csv(SAMPLE_INVENTORY), hide_index=True)
            st.write("**Comparable listings CSV** (similar cars listed for sale elsewhere):")
            st.dataframe(pd.read_csv(SAMPLE_COMPARABLES), hide_index=True)
        st.stop()
    inventory_source, comparables_source = inventory_file, comparables_file
else:
    inventory_source, comparables_source = SAMPLE_INVENTORY, SAMPLE_COMPARABLES

errors = []
inventory = comparables = None
try:
    inventory = pricing.clean_inventory(pricing.read_csv(inventory_source, "Inventory file"))
except pricing.PricingDataError as exc:
    errors.append(str(exc))
try:
    comparables = pricing.clean_comparables(
        pricing.read_csv(comparables_source, "Comparable listings file")
    )
except pricing.PricingDataError as exc:
    errors.append(str(exc))

if errors:
    for message in errors:
        st.error(message)
    st.stop()

report = pricing.build_report(inventory, comparables)

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
counts = report["status"].value_counts()
c1, c2, c3, c4 = st.columns(4)
c1.metric("Cars reviewed", len(report))
c2.metric(pricing.STATUS_REVIEW, int(counts.get(pricing.STATUS_REVIEW, 0)))
c3.metric(pricing.STATUS_MONITOR, int(counts.get(pricing.STATUS_MONITOR, 0)))
c4.metric(pricing.STATUS_LIMITED, int(counts.get(pricing.STATUS_LIMITED, 0)))

# ---------------------------------------------------------------------------
# Ranked table
# ---------------------------------------------------------------------------
st.subheader("Ranked report")
st.caption("Cars flagged for a price review come first, then the longest on the lot.")

display = report.copy()
# Year and mileage stay in the downloaded CSV; on screen the year joins the name.
display["vehicle"] = display["year"].astype(str) + " " + display["vehicle"]
display = display.drop(columns=["year", "mileage"])
display["status"] = display["status"].map(lambda s: f"{STATUS_ICONS.get(s, '')} {s}")
# Show money as text so blanks read "—" and negative gaps read "-$100".
display["comparable_median"] = display["comparable_median"].map(
    lambda v: "—" if pd.isna(v) else f"${v:,.0f}"
)
display["price_gap"] = display["price_gap"].map(
    lambda v: "—" if pd.isna(v) else f"{'+' if v > 0 else '-' if v < 0 else ''}${abs(v):,.0f}"
)
st.dataframe(
    display,
    hide_index=True,
    width="stretch",
    column_config={
        "rank": st.column_config.NumberColumn("Rank", width=50),
        "stock_id": "Stock #",
        "vehicle": "Vehicle",
        "asking_price": st.column_config.NumberColumn("Asking price", format="$%,.0f"),
        "days_on_lot": st.column_config.NumberColumn("Days on lot"),
        "match_count": st.column_config.NumberColumn("Matches"),
        "comparable_median": st.column_config.TextColumn("Comparable median"),
        "price_gap": st.column_config.TextColumn("Price gap"),
        "status": st.column_config.TextColumn("Status", width=220),
    },
)

st.download_button(
    "Download ranked report (CSV)",
    data=report.to_csv(index=False).encode("utf-8"),
    file_name="pricing_review.csv",
    mime="text/csv",
)

# ---------------------------------------------------------------------------
# Car detail
# ---------------------------------------------------------------------------
st.subheader("Car detail")
labels = {
    row.stock_id: f"#{row.rank} · {row.stock_id} · {row.year} {row.vehicle} — {row.status}"
    for row in report.itertuples()
}
selected = st.selectbox(
    "Select a car to see its comparable listings",
    options=list(labels),
    format_func=labels.get,
)
row = report.loc[report["stock_id"] == selected].iloc[0]

icon = STATUS_ICONS.get(row["status"], "")
st.markdown(f"### {icon} {row['status']}")
explanation = pricing.explain(row)
if row["status"] == pricing.STATUS_REVIEW:
    st.warning(explanation)
elif row["status"] == pricing.STATUS_LIMITED:
    st.info(explanation)
else:
    st.success(explanation)

matches = pricing.matches_for(selected, inventory, comparables)
st.write(f"**Listings used in this comparison ({len(matches)})**")
if matches.empty:
    st.write("No comparable listings matched this car.")
else:
    st.dataframe(
        matches,
        hide_index=True,
        width="stretch",
        column_config={
            "year": st.column_config.NumberColumn("year", format="%d"),
            "mileage": st.column_config.NumberColumn("mileage", format="%,d"),
            "asking_price": st.column_config.NumberColumn("asking_price", format="$%,.0f"),
        },
    )
