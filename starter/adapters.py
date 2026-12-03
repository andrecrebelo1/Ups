"""Adapters: turn a raw dataset into the standard schema  date, segment, service, pieces, revenue.

`online_retail_to_standard` maps the public UCI "Online Retail II" dataset (CC BY 4.0 per its UCI page)
to a PARCEL-LIKE shape so the whole pipeline can be demoed if UPS gives no data:
    pieces  = Quantity                      revenue = Quantity * Price
    segment = country bucket (UK / EU / RoW)
    service = unit-price tier of the product (economy / standard / premium)  <- an ANALOGUE, say so
Status: tested ONLY on a tiny hand-made frame with the same columns - NOT run on the real file
(downloads were not possible when this was written). Check column names on the real file first.
"""
from __future__ import annotations

import pandas as pd

STANDARD_COLS = ["date", "segment", "service", "pieces", "revenue"]
EU = {
    "Austria", "Belgium", "Cyprus", "Denmark", "EIRE", "Finland", "France", "Germany", "Greece", "Italy",
    "Lithuania", "Malta", "Netherlands", "Poland", "Portugal", "Spain", "Sweden", "Channel Islands",
    "Czech Republic", "Iceland", "Norway", "Switzerland", "European Community",
}


def validate_schema(df: pd.DataFrame) -> pd.DataFrame:
    missing = [c for c in STANDARD_COLS if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns {missing}. Expected {STANDARD_COLS}. Got {list(df.columns)}")
    out = df[STANDARD_COLS].copy()
    out["date"] = pd.to_datetime(out["date"])
    if (out["pieces"] <= 0).any():
        raise ValueError("pieces must be > 0 (drop returns/cancellations before loading)")
    return out


def online_retail_to_standard(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.rename(columns={"UnitPrice": "Price", "CustomerID": "Customer ID"}).copy()
    df = df[~df["Invoice"].astype(str).str.startswith("C")]  # cancellations
    df = df[(df["Quantity"] > 0) & (df["Price"] > 0)]
    df["date"] = pd.to_datetime(df["InvoiceDate"]).dt.normalize()
    df["pieces"] = df["Quantity"].astype(float)
    df["revenue"] = df["Quantity"] * df["Price"]
    df["segment"] = df["Country"].map(lambda c: "UK" if c == "United Kingdom" else ("EU" if c in EU else "RoW"))
    med = df.groupby("StockCode")["Price"].median()
    q1, q2 = med.quantile([1 / 3, 2 / 3])
    tier = med.map(lambda p: "economy" if p <= q1 else ("standard" if p <= q2 else "premium"))
    df["service"] = df["StockCode"].map(tier)
    out = df.groupby(["date", "segment", "service"], as_index=False)[["pieces", "revenue"]].sum()
    return validate_schema(out)


def load_any(path: str) -> pd.DataFrame:
    """CSV in standard schema, or an Online Retail II .xlsx/.csv (needs `pip install openpyxl` for xlsx)."""
    if path.lower().endswith((".xlsx", ".xls")):
        sheets = pd.read_excel(path, sheet_name=None)
        return online_retail_to_standard(pd.concat(sheets.values(), ignore_index=True))
    raw = pd.read_csv(path)
    if set(STANDARD_COLS) <= set(raw.columns):
        return validate_schema(raw)
    return online_retail_to_standard(raw)
