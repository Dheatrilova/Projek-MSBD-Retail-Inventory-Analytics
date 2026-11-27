"""Read-only data access for the Retail Inventory Analytics dashboard.

Supabase is the source for the normalized relational fact/dimension tables.
MongoDB is the source for latest inventory snapshots, restock recommendations,
and ETL monitoring. No write operation is performed here.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient
from supabase import create_client

ROOT = Path(__file__).resolve().parents[1]

# Membaca konfigurasi dari folder utama proyek
ENV_FILE = ROOT / ".env"

if not ENV_FILE.exists():
    raise FileNotFoundError(
        f"File .env tidak ditemukan: {ENV_FILE}"
    )

load_dotenv(ENV_FILE, override=True)

SUPABASE_PAGE_SIZE = 1000


def _load_config() -> dict[str, str]:
    load_dotenv(ROOT / ".env", override=False)
    required = (
        "SUPABASE_URL",
        "SUPABASE_SERVICE_ROLE_KEY",
        "MONGODB_URI",
    )
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(
            "Konfigurasi .env belum lengkap: "
            + ", ".join(missing)
            + ". Salin .env.example menjadi .env lalu isi kredensial."
        )

    return {
        "supabase_url": os.environ["SUPABASE_URL"].strip(),
        "supabase_key": os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip(),
        "mongodb_uri": os.environ["MONGODB_URI"].strip(),
        "mongodb_database": os.getenv(
            "MONGODB_DATABASE", "retail_inventory"
        ).strip(),
    }


def _fetch_supabase_table(
    client: Any,
    table_name: str,
    order_by: str | list[str] | None = None,
    page_size: int = SUPABASE_PAGE_SIZE,
) -> pd.DataFrame:
    """Fetch every row using PostgREST range pagination."""
    rows: list[dict[str, Any]] = []
    offset = 0

    while True:
        query = client.table(table_name).select("*")
        if isinstance(order_by, str):
            query = query.order(order_by)
        elif order_by:
            for column in order_by:
                query = query.order(column)

        response = query.range(offset, offset + page_size - 1).execute()
        page = response.data or []
        rows.extend(page)

        if len(page) < page_size:
            break
        offset += page_size

    return pd.DataFrame(rows)


def _string_key(series: pd.Series) -> pd.Series:
    return series.astype("string").fillna("")


def _build_enriched_fact(supabase: Any) -> pd.DataFrame:
    """Join the exact normalized tables populated by etl/pipeline.py."""
    fact = _fetch_supabase_table(
        supabase, "fact_inventory_daily",
        order_by=["date_id", "store_id", "product_id"]
    )
    if fact.empty:
        raise RuntimeError(
            "Tabel fact_inventory_daily kosong. Jalankan ETL terlebih dahulu."
        )

    required_fact_columns = {
        "date_id", "store_id", "product_id", "category_id", "region_id",
        "weather_id", "seasonality_id", "inventory_level", "units_sold",
        "units_ordered", "demand_forecast", "price", "discount",
        "holiday_promotion", "competitor_pricing", "demand_forecast_status",
    }
    missing = required_fact_columns - set(fact.columns)
    if missing:
        raise RuntimeError(
            "Kolom fact_inventory_daily tidak sesuai struktur ETL: "
            + ", ".join(sorted(missing))
        )

    # Dimension tables are fetched from the same Supabase schema as the ETL.
    dim_date = _fetch_supabase_table(supabase, "dim_date")
    dim_category = _fetch_supabase_table(supabase, "dim_category")
    dim_region = _fetch_supabase_table(supabase, "dim_region")
    dim_weather = _fetch_supabase_table(supabase, "dim_weather_condition")
    dim_seasonality = _fetch_supabase_table(supabase, "dim_seasonality")
    dim_store = _fetch_supabase_table(supabase, "dim_store")
    dim_product = _fetch_supabase_table(supabase, "dim_product")

    required_dimensions = {
        "dim_date": {"date_id", "date"},
        "dim_category": {"category_id", "category_name"},
        "dim_region": {"region_id", "region_name"},
        "dim_weather_condition": {"weather_id", "weather_condition"},
        "dim_seasonality": {"seasonality_id", "seasonality_name"},
        "dim_store": {"store_id"},
        "dim_product": {"product_id"},
    }
    dimension_frames = {
        "dim_date": dim_date,
        "dim_category": dim_category,
        "dim_region": dim_region,
        "dim_weather_condition": dim_weather,
        "dim_seasonality": dim_seasonality,
        "dim_store": dim_store,
        "dim_product": dim_product,
    }
    for name, expected in required_dimensions.items():
        frame = dimension_frames[name]
        if frame.empty:
            raise RuntimeError(f"Tabel {name} kosong atau tidak dapat dibaca.")
        absent = expected - set(frame.columns)
        if absent:
            raise RuntimeError(
                f"Struktur {name} tidak sesuai. Kolom hilang: "
                + ", ".join(sorted(absent))
            )

    # Use string join keys to avoid integer/string differences from the API.
    fact["_date_key"] = _string_key(fact["date_id"])
    dim_date["_date_key"] = _string_key(dim_date["date_id"])
    fact = fact.merge(
        dim_date[["_date_key", "date"]],
        on="_date_key",
        how="left",
        validate="many_to_one",
    )

    joins = [
        ("category_id", dim_category, "category_id", "category_name", "category"),
        ("region_id", dim_region, "region_id", "region_name", "region"),
        ("weather_id", dim_weather, "weather_id", "weather_condition", "weather_condition"),
        ("seasonality_id", dim_seasonality, "seasonality_id", "seasonality_name", "seasonality"),
    ]
    for fact_key, dimension, dim_key, label_col, output_col in joins:
        left_key = f"_{fact_key}_key"
        right_key = f"_{dim_key}_key"
        fact[left_key] = _string_key(fact[fact_key])
        dimension[right_key] = _string_key(dimension[dim_key])
        lookup = dimension[[right_key, label_col]].rename(
            columns={label_col: output_col}
        )
        fact = fact.merge(
            lookup,
            left_on=left_key,
            right_on=right_key,
            how="left",
            validate="many_to_one",
        )
        fact.drop(columns=[left_key, right_key], inplace=True)

    fact["date"] = pd.to_datetime(fact["date"], errors="coerce")
    numeric_columns = [
        "inventory_level", "units_sold", "units_ordered", "demand_forecast",
        "price", "discount", "competitor_pricing",
    ]
    for column in numeric_columns:
        fact[column] = pd.to_numeric(fact[column], errors="coerce")

    # Product and store dimensions intentionally only contain their IDs.
    # No product/store names are fabricated.
    fact["store_id"] = fact["store_id"].astype(str)
    fact["product_id"] = fact["product_id"].astype(str)
    fact["category"] = fact["category"].fillna("Tidak terpetakan")
    fact["region"] = fact["region"].fillna("Tidak terpetakan")
    fact["weather_condition"] = fact["weather_condition"].fillna("Tidak terpetakan")
    fact["seasonality"] = fact["seasonality"].fillna("Tidak terpetakan")

    helper_columns = [
        c for c in fact.columns
        if c.startswith("_") or c.endswith("_key")
    ]
    if helper_columns:
        fact.drop(columns=helper_columns, inplace=True)

    return fact


def _read_latest_inventory(db: Any) -> pd.DataFrame:
    """One latest snapshot per store-product pair, not the sum of history."""
    pipeline = [
        {"$sort": {"date": -1}},
        {
            "$group": {
                "_id": {
                    "store_id": "$store_id",
                    "product_id": "$product_id",
                },
                "date": {"$first": "$date"},
                "inventory_level": {"$first": "$inventory_level"},
                "units_sold": {"$first": "$units_sold"},
                "units_ordered": {"$first": "$units_ordered"},
                "category": {"$first": "$category"},
                "region": {"$first": "$region"},
            }
        },
        {
            "$project": {
                "_id": 0,
                "store_id": "$_id.store_id",
                "product_id": "$_id.product_id",
                "date": 1,
                "inventory_level": 1,
                "units_sold": 1,
                "units_ordered": 1,
                "category": 1,
                "region": 1,
            }
        },
    ]
    rows = list(db.inventory_logs.aggregate(pipeline, allowDiskUse=True))
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame

    frame["store_id"] = frame["store_id"].astype(str)
    frame["product_id"] = frame["product_id"].astype(str)
    frame["date"] = pd.to_datetime(frame["date"], errors="coerce", utc=True)
    frame["date"] = frame["date"].dt.tz_convert(None)
    for column in ("inventory_level", "units_sold", "units_ordered"):
        if column in frame.columns:
            frame[column] = pd.to_numeric(
                frame[column], errors="coerce"
            ).fillna(0)
    return frame


def _read_latest_restock(db: Any) -> tuple[pd.DataFrame, dict[str, Any] | None]:
    latest = db.restock_logs.find_one(
        {},
        {"_id": 0, "run_id": 1, "source_batch_id": 1, "generated_at": 1},
        sort=[("generated_at", -1)],
    )
    if not latest or not latest.get("run_id"):
        return pd.DataFrame(), latest

    rows = list(
        db.restock_logs.find(
            {"run_id": latest["run_id"]},
            {"_id": 0},
        ).sort("recommended_quantity", -1)
    )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame, latest

    for column in (
        "current_stock", "average_daily_sales", "recommended_quantity"
    ):
        if column in frame.columns:
            frame[column] = pd.to_numeric(
                frame[column], errors="coerce"
            ).fillna(0)

    if "generated_at" in frame.columns:
        frame["generated_at"] = pd.to_datetime(
            frame["generated_at"], errors="coerce", utc=True
        )
    if "date" in frame.columns:
        frame["date"] = pd.to_datetime(
            frame["date"], errors="coerce", utc=True
        )
    return frame, latest


def load_dashboard_data() -> dict[str, Any]:
    """Connect to the two databases and return real project data."""
    config = _load_config()
    supabase = create_client(
        config["supabase_url"], config["supabase_key"]
    )
    mongo_client = MongoClient(
        config["mongodb_uri"],
        serverSelectionTimeoutMS=15000,
        connectTimeoutMS=15000,
        socketTimeoutMS=60000,
    )

    try:
        mongo_client.admin.command("ping")
        db = mongo_client[config["mongodb_database"]]

        required_collections = {
            "inventory_logs", "stock_movements", "restock_logs",
            "analytics_logs", "etl_logs",
        }
        existing = set(db.list_collection_names())
        missing = required_collections - existing
        if missing:
            raise RuntimeError(
                "Collection MongoDB belum tersedia: "
                + ", ".join(sorted(missing))
            )

        fact = _build_enriched_fact(supabase)
        inventory = _read_latest_inventory(db)
        restock, latest_restock = _read_latest_restock(db)

        latest_etl = db.etl_logs.find_one(
            {}, {"_id": 0}, sort=[("started_at", -1)]
        )
        latest_analytics = db.analytics_logs.find_one(
            {}, {"_id": 0}, sort=[("generated_at", -1)]
        )
        collection_counts = {
            name: db[name].count_documents({})
            for name in sorted(required_collections)
        }

        return {
            "fact": fact,
            "inventory": inventory,
            "restock": restock,
            "latest_restock": latest_restock,
            "latest_etl": latest_etl,
            "latest_analytics": latest_analytics,
            "collection_counts": collection_counts,
            "database_name": config["mongodb_database"],
        }
    finally:
        mongo_client.close()
