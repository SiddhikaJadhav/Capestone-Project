#!/usr/bin/env python3
"""Chunked, reproducible cleaning pipeline for the Indian E-commerce EDA capstone."""
import argparse
from pathlib import Path
import numpy as np
import pandas as pd

CAT_COLS = [
    "product_category", "sub_category", "payment_mode", "order_status",
    "return_reason", "buyer_state", "seller_state", "customer_segment",
    "device_type", "browser_type", "loyalty_member"
]
STATE_MAP = {
    "MAHARASHTRA":"MH", "DELHI":"DL", "KARNATAKA":"KA", "TAMIL NADU":"TN",
    "GUJARAT":"GJ", "ANDHRA PRADESH":"AP", "UTTAR PRADESH":"UP",
    "WEST BENGAL":"WB", "HARYANA":"HR", "PUNJAB":"PN",
    "RAJASTHAN":"RJ", "MADHYA PRADESH":"MP"
}

def parse_dates(series):
    return pd.to_datetime(series, format="mixed", dayfirst=True, errors="coerce")

def normalize_categories(frame):
    for col in CAT_COLS:
        if col in frame:
            frame[col] = frame[col].astype("string").str.strip().str.title()
    for col in ["buyer_state", "seller_state"]:
        if col in frame:
            frame[col] = frame[col].astype("string").str.strip().str.upper().replace(STATE_MAP)
    for col in ["transaction_id", "product_id"]:
        if col in frame:
            frame[col] = frame[col].astype("string").str.strip().str.upper()
    return frame

def collect_category_medians(input_path, chunksize):
    """Exact medians for the numeric fields used in category-wise imputation."""
    fields = ["product_category", "discount_percent", "seller_rating",
              "customer_rating", "shipping_cost"]
    buckets = {}
    for chunk in pd.read_csv(input_path, usecols=fields, chunksize=chunksize, low_memory=False):
        chunk["product_category"] = chunk["product_category"].astype("string").str.strip().str.title()
        for col in fields[1:]:
            chunk[col] = pd.to_numeric(chunk[col], errors="coerce")
        chunk.loc[~chunk["discount_percent"].between(0, 100), "discount_percent"] = np.nan
        chunk.loc[(chunk["shipping_cost"] < 0) | (chunk["shipping_cost"] > 500), "shipping_cost"] = np.nan
        for category, group in chunk.groupby("product_category", dropna=False):
            key = str(category)
            if key not in buckets:
                buckets[key] = {c: [] for c in fields[1:]}
            for col in fields[1:]:
                vals = group[col].dropna().to_numpy(dtype="float64")
                if vals.size:
                    buckets[key][col].append(vals)
    medians = {}
    all_values = {c: [] for c in fields[1:]}
    for category, coldata in buckets.items():
        medians[category] = {}
        for col, arrays in coldata.items():
            vals = np.concatenate(arrays) if arrays else np.array([], dtype=float)
            medians[category][col] = float(np.median(vals)) if vals.size else np.nan
            if vals.size:
                all_values[col].append(vals)
    global_medians = {}
    for col, arrays in all_values.items():
        vals = np.concatenate(arrays) if arrays else np.array([], dtype=float)
        global_medians[col] = float(np.median(vals)) if vals.size else np.nan
    return medians, global_medians

def clean_chunk(chunk, medians, global_medians):
    original_n = len(chunk)
    chunk = normalize_categories(chunk)
    # Numeric conversion
    numeric = ["user_id","product_price","discount_percent","final_price","quantity",
               "delivery_days","return_flag","seller_rating","customer_rating",
               "gst_amount","shipping_cost","refund_amount","session_duration_min","has_reviews"]
    for col in numeric:
        chunk[col] = pd.to_numeric(chunk[col], errors="coerce")
    chunk["original_shipping_cost"] = chunk["shipping_cost"]
    chunk["original_final_price"] = chunk["final_price"]
    chunk["original_discount_percent"] = chunk["discount_percent"]

    # Binary values use nullable integer to preserve missing flags.
    for col in ["return_flag", "has_reviews"]:
        chunk[col] = chunk[col].round().astype("Int64")

    for col in ["transaction_date", "delivery_date", "return_date"]:
        chunk[col] = parse_dates(chunk[col])

    chunk["invalid_discount_flag"] = (
        chunk["discount_percent"].lt(0) | chunk["discount_percent"].gt(100)
    )
    chunk.loc[chunk["invalid_discount_flag"], "discount_percent"] = np.nan

    categories = chunk["product_category"].astype("string")
    for col in ["discount_percent", "seller_rating", "customer_rating", "shipping_cost"]:
        lookup = categories.map({k: v[col] for k, v in medians.items()})
        chunk[col] = chunk[col].fillna(lookup).fillna(global_medians[col])

    chunk["payment_mode"] = chunk["payment_mode"].fillna("Unknown")
    chunk["loyalty_member"] = chunk["loyalty_member"].fillna("Unknown")

    chunk["calculated_final_price"] = (
        chunk["product_price"] * (1 - chunk["discount_percent"] / 100)
    )
    chunk["price_mismatch"] = ~np.isclose(
        chunk["final_price"].fillna(-999999),
        chunk["calculated_final_price"].fillna(-999999),
        rtol=0.001, atol=0.01
    )
    chunk["final_price"] = chunk["calculated_final_price"]

    chunk["delivery_before_order_flag"] = (
        chunk["delivery_date"].notna() & chunk["transaction_date"].notna()
        & chunk["delivery_date"].lt(chunk["transaction_date"])
    )
    chunk.loc[chunk["delivery_before_order_flag"], "delivery_date"] = pd.NaT
    chunk["delivery_days"] = (
        chunk["delivery_date"] - chunk["transaction_date"]
    ).dt.days
    chunk.loc[chunk["delivery_days"].lt(0), "delivery_days"] = np.nan

    chunk["return_reason_without_flag"] = (
        chunk["return_flag"].eq(0) & chunk["return_reason"].notna()
    )
    chunk["return_date_without_flag"] = (
        chunk["return_flag"].eq(0) & chunk["return_date"].notna()
    )
    chunk["return_days"] = (
        chunk["return_date"] - chunk["transaction_date"]
    ).dt.days
    chunk.loc[chunk["return_days"].lt(0), "return_days"] = np.nan

    chunk["negative_shipping_flag"] = chunk["shipping_cost"].lt(0)
    chunk["high_shipping_flag"] = chunk["shipping_cost"].gt(500)
    invalid_shipping = chunk["negative_shipping_flag"] | chunk["high_shipping_flag"]
    chunk.loc[invalid_shipping, "shipping_cost"] = np.nan
    # Impute any remaining shipping missingness from category/global medians.
    categories = chunk["product_category"].astype("string")
    ship_lookup = categories.map({k: v["shipping_cost"] for k, v in medians.items()})
    chunk["shipping_cost"] = chunk["shipping_cost"].fillna(ship_lookup).fillna(global_medians["shipping_cost"])

    chunk["extreme_session_flag"] = chunk["session_duration_min"].gt(600)
    chunk["extreme_price_flag"] = chunk["product_price"].gt(500000)
    chunk["extreme_delivery_flag"] = chunk["delivery_days"].gt(30)

    chunk = chunk[
        (chunk["product_price"].isna() | chunk["product_price"].ge(0))
        & (chunk["final_price"].isna() | chunk["final_price"].ge(0))
    ].copy()

    chunk["revenue"] = chunk["final_price"] * chunk["quantity"] * 1.18
    chunk["order_value"] = chunk["final_price"] * chunk["quantity"]
    chunk["delivery_type"] = np.where(
        chunk["buyer_state"].eq(chunk["seller_state"]), "Intrastate", "Interstate"
    )
    chunk["year"] = chunk["transaction_date"].dt.year
    chunk["month"] = chunk["transaction_date"].dt.month
    chunk["month_name"] = chunk["transaction_date"].dt.month_name()
    chunk["day_name"] = chunk["transaction_date"].dt.day_name()
    chunk["season"] = chunk["month"].map({
        12:"Winter",1:"Winter",2:"Winter",3:"Summer",4:"Summer",5:"Summer",
        6:"Monsoon",7:"Monsoon",8:"Monsoon",9:"Monsoon",10:"Festive",11:"Festive"
    })
    chunk["on_time_5day_proxy"] = np.where(
        chunk["delivery_days"].notna(), chunk["delivery_days"].le(5).astype(float), np.nan
    )
    return chunk

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--chunksize", type=int, default=100_000)
    args = parser.parse_args()
    input_path, output_path = Path(args.input), Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    medians, global_medians = collect_category_medians(input_path, args.chunksize)
    seen_ids = set()
    first_write = True
    rows_in = rows_out = duplicates = 0
    for chunk in pd.read_csv(input_path, chunksize=args.chunksize, low_memory=False):
        rows_in += len(chunk)
        # Drop duplicate non-null IDs across chunk boundaries.
        ids = chunk["transaction_id"].astype("string").str.strip().str.upper()
        duplicate_mask = ids.notna() & ids.isin(seen_ids)
        new_ids = ids[ids.notna() & ~duplicate_mask]
        seen_ids.update(new_ids.tolist())
        duplicates += int(duplicate_mask.sum())
        chunk = chunk.loc[~duplicate_mask].copy()
        cleaned = clean_chunk(chunk, medians, global_medians)
        rows_out += len(cleaned)
        cleaned.to_csv(output_path, mode="w" if first_write else "a",
                       header=first_write, index=False)
        first_write = False
        print(f"Processed {rows_in:,} input rows; wrote {rows_out:,} cleaned rows", flush=True)

    print(f"Done. Input rows={rows_in:,}; output rows={rows_out:,}; duplicate IDs removed={duplicates:,}")
    print(f"Cleaned file: {output_path}")

if __name__ == "__main__":
    main()
