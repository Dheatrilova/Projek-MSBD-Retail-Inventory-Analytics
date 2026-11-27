"""
Retail Inventory Analytics - Python ETL
Mengisi Supabase PostgreSQL dan MongoDB dari dataset hasil Tahap 1.

Jalankan dari root project:
    python -m pip install -r requirements.txt
    salin .env.example menjadi .env dan isi credential
    python etl/pipeline.py

ETL bersifat idempotent untuk:
- Supabase dimension tables dan fact_inventory_daily (upsert)
- MongoDB inventory_logs (upsert dengan unique key date/store/product)

Catatan:
- stock_movements sengaja tidak diisi: dataset Kaggle tidak memiliki event
  transaksi barang masuk/keluar aktual.
- restock_logs menggunakan asumsi simulasi yang dicantumkan di dokumen.
"""

from __future__ import annotations

import math
import os
import sys
import time
import uuid
from datetime import datetime, date, time as dt_time, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne
from supabase import create_client


ROOT = Path(__file__).resolve().parents[1]
DATA_NORMALIZED = ROOT / "data" / "normalized"
DATA_CLEANED = ROOT / "data" / "cleaned" / "retail_inventory_cleaned.csv"

DIMENSION_FILES = {
    "dim_date": "dim_date.csv",
    "dim_store": "dim_store.csv",
    "dim_product": "dim_product.csv",
    "dim_category": "dim_category.csv",
    "dim_region": "dim_region.csv",
    "dim_weather_condition": "dim_weather_condition.csv",
    "dim_seasonality": "dim_seasonality.csv",
}

SUPABASE_BATCH_SIZE = 500
MONGO_BATCH_SIZE = 1000


def load_config() -> dict[str, Any]:
    load_dotenv(ROOT / ".env")
    required = ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY", "MONGODB_URI"]
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        raise RuntimeError(
            "Konfigurasi belum lengkap pada file .env: " + ", ".join(missing)
            + ". Salin .env.example menjadi .env lalu isi nilainya."
        )

    return {
        "supabase_url": os.environ["SUPABASE_URL"].strip(),
        "supabase_key": os.environ["SUPABASE_SERVICE_ROLE_KEY"].strip(),
        "mongodb_uri": os.environ["MONGODB_URI"].strip(),
        "mongodb_database": os.getenv("MONGODB_DATABASE", "retail_inventory").strip(),
        "lead_time_days": int(os.getenv("RESTOCK_LEAD_TIME_DAYS", "7")),
        "safety_stock_days": int(os.getenv("SAFETY_STOCK_DAYS", "2")),
        "lookback_days": int(os.getenv("SALES_LOOKBACK_DAYS", "30")),
    }


def read_csv_required(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    return pd.read_csv(path)


def records_from_df(df: pd.DataFrame) -> list[dict[str, Any]]:
    """Ubah DataFrame ke record Python-native; NaN menjadi None."""
    records = []
    for row in df.to_dict(orient="records"):
        clean_row = {}
        for key, value in row.items():
            if pd.isna(value):
                clean_row[key] = None
            elif hasattr(value, "item"):
                clean_row[key] = value.item()
            else:
                clean_row[key] = value
        records.append(clean_row)
    return records


def chunks(items: list[dict[str, Any]], size: int):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def upsert_supabase(client, table: str, rows: list[dict[str, Any]], conflict: str) -> int:
    total = 0
    for batch in chunks(rows, SUPABASE_BATCH_SIZE):
        # returning=minimal mengurangi payload balik dari API.
        client.table(table).upsert(
            batch,
            on_conflict=conflict,
            returning="minimal"
        ).execute()
        total += len(batch)
        print(f"  Supabase {table}: {total:,}/{len(rows):,}")
    return total


def ensure_mongo_indexes(db) -> None:
    """Buat index yang diperlukan. Aman dijalankan berulang kali."""
    db.inventory_logs.create_index(
        [("date", 1), ("store_id", 1), ("product_id", 1)],
        unique=True,
        name="uq_inventory_date_store_product"
    )
    db.inventory_logs.create_index(
        [("product_id", 1), ("date", -1)],
        name="idx_inventory_product_date"
    )
    db.inventory_logs.create_index(
        [("store_id", 1), ("date", -1)],
        name="idx_inventory_store_date"
    )
    db.stock_movements.create_index(
        [("movement_id", 1)],
        unique=True,
        name="uq_stock_movement_id"
    )
    db.stock_movements.create_index(
        [("store_id", 1), ("product_id", 1), ("event_at", -1)],
        name="idx_movement_store_product_event"
    )
    db.restock_logs.create_index(
        [("run_id", 1), ("date", 1), ("store_id", 1), ("product_id", 1)],
        unique=True,
        name="uq_restock_run_date_store_product"
    )
    db.restock_logs.create_index(
        [("status", 1), ("generated_at", -1)],
        name="idx_restock_status_generated"
    )
    db.analytics_logs.create_index(
        [("analysis_type", 1), ("generated_at", -1)],
        name="idx_analytics_type_generated"
    )
    db.etl_logs.create_index(
        [("batch_id", 1)],
        unique=True,
        name="uq_etl_batch_id"
    )
    db.etl_logs.create_index(
        [("started_at", -1)],
        name="idx_etl_started_at"
    )


def require_mongo_collections(db) -> None:
    required = {
        "inventory_logs", "stock_movements", "restock_logs",
        "analytics_logs", "etl_logs"
    }
    existing = set(db.list_collection_names())
    missing = sorted(required - existing)
    if missing:
        raise RuntimeError(
            "Collection MongoDB belum ada: " + ", ".join(missing)
            + ". Buat collection sesuai panduan MongoDB Compass terlebih dahulu."
        )


def mongo_utc_datetime(date_text: str) -> datetime:
    # PyMongo menyimpan datetime aware sebagai BSON Date UTC.
    dt = datetime.combine(date.fromisoformat(str(date_text)), dt_time.min)
    return dt.replace(tzinfo=timezone.utc)


def make_mongo_inventory_docs(clean_df: pd.DataFrame, batch_id: str) -> list[dict[str, Any]]:
    docs = []
    created_at = datetime.now(timezone.utc)

    for row in clean_df.itertuples(index=False):
        forecast = None if pd.isna(row.demand_forecast) else float(row.demand_forecast)

        docs.append({
            "date": mongo_utc_datetime(row.date),
            "store_id": str(row.store_id),
            "product_id": str(row.product_id),
            "category": str(row.category),
            "region": str(row.region),
            "weather_condition": str(row.weather_condition),
            "seasonality": str(row.seasonality),
            "inventory_level": int(row.inventory_level),
            "units_sold": int(row.units_sold),
            "units_ordered": int(row.units_ordered),
            "demand_forecast": forecast,
            "price": float(row.price),
            "discount": int(row.discount),
            "holiday_promotion": bool(int(row.holiday_promotion)),
            "competitor_pricing": float(row.competitor_pricing),
            "demand_forecast_status": str(row.demand_forecast_status),
            "source": {
                "dataset": "Kaggle Retail Store Inventory Forecasting Dataset",
                "file_name": "retail_inventory_cleaned.csv"
            },
            "batch_id": batch_id,
            "created_at": created_at
        })
    return docs


def upsert_mongo_inventory(db, docs: list[dict[str, Any]]) -> int:
    collection = db.inventory_logs
    total = 0

    for batch in chunks(docs, MONGO_BATCH_SIZE):
        operations = []
        for doc in batch:
            key = {
                "date": doc["date"],
                "store_id": doc["store_id"],
                "product_id": doc["product_id"]
            }
            operations.append(UpdateOne(key, {"$set": doc}, upsert=True))

        result = collection.bulk_write(operations, ordered=False)
        total += len(batch)
        print(
            f"  MongoDB inventory_logs: {total:,}/{len(docs):,} "
            f"(upserted batch: {result.upserted_count}, modified: {result.modified_count})"
        )
    return total


def create_restock_recommendations(
    clean_df: pd.DataFrame,
    batch_id: str,
    lead_time_days: int,
    safety_stock_days: int,
    lookback_days: int
) -> list[dict[str, Any]]:
    """
    Membuat rekomendasi pada tanggal observasi terakhir per store-product.

    Asumsi eksplisit proyek:
      target stock = rata-rata penjualan harian lookback
                    x (lead time + safety stock)
      recommended quantity = max(0, ceil(target stock - current stock))

    Lead time 7 hari dan safety stock 2 hari adalah asumsi simulasi,
    bukan nilai yang disediakan dataset.
    """
    df = clean_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    latest_date = df["date"].max()
    cutoff = latest_date - pd.Timedelta(days=lookback_days - 1)
    window = df[df["date"] >= cutoff].copy()

    averages = (
        window.groupby(["store_id", "product_id"], as_index=False)["units_sold"]
        .mean()
        .rename(columns={"units_sold": "average_daily_sales"})
    )

    latest = (
        df.sort_values("date")
        .groupby(["store_id", "product_id"], as_index=False)
        .tail(1)[["date", "store_id", "product_id", "inventory_level"]]
    )

    joined = latest.merge(averages, on=["store_id", "product_id"], how="left")
    generated_at = datetime.now(timezone.utc)
    cover_days = lead_time_days + safety_stock_days
    recommendations = []

    for row in joined.itertuples(index=False):
        avg_sales = float(row.average_daily_sales or 0)
        current_stock = int(row.inventory_level)
        target_stock = avg_sales * cover_days
        recommended_qty = max(0, int(math.ceil(target_stock - current_stock)))
        recommendations.append({
            "run_id": batch_id,
            "date": mongo_utc_datetime(pd.Timestamp(row.date).strftime("%Y-%m-%d")),
            "store_id": str(row.store_id),
            "product_id": str(row.product_id),
            "current_stock": current_stock,
            "average_daily_sales": round(avg_sales, 4),
            "recommended_quantity": recommended_qty,
            "status": "RECOMMENDED" if recommended_qty > 0 else "NORMAL",
            "calculation_method": (
                f"30_day_average_sales_x_{lead_time_days}_day_lead_time"
                f"_plus_{safety_stock_days}_day_safety_stock_minus_current_stock"
                if lookback_days == 30 else
                f"{lookback_days}_day_average_sales_x_{cover_days}_days_minus_current_stock"
            ),
            "generated_at": generated_at,
            "source_batch_id": batch_id
        })

    return recommendations


def insert_mongo_documents(db, collection_name: str, docs: list[dict[str, Any]]) -> int:
    if not docs:
        return 0
    collection = db[collection_name]
    # Dokumen rekomendasi memakai key unik per batch; analytics satu dokumen per batch.
    if collection_name == "restock_logs":
        operations = []
        for doc in docs:
            key = {
                "run_id": doc["run_id"],
                "date": doc["date"],
                "store_id": doc["store_id"],
                "product_id": doc["product_id"]
            }
            operations.append(UpdateOne(key, {"$set": doc}, upsert=True))
        collection.bulk_write(operations, ordered=False)
    else:
        collection.insert_many(docs, ordered=False)
    return len(docs)


def build_analytics_doc(clean_df: pd.DataFrame, restock_docs: list[dict[str, Any]], batch_id: str):
    dates = pd.to_datetime(clean_df["date"])
    latest_date = dates.max()
    latest = clean_df[dates == latest_date]
    low_or_restock = sum(1 for d in restock_docs if d["recommended_quantity"] > 0)

    return {
        "analysis_type": "ETL_INVENTORY_SUMMARY",
        "period_start": mongo_utc_datetime(dates.min().strftime("%Y-%m-%d")),
        "period_end": mongo_utc_datetime(latest_date.strftime("%Y-%m-%d")),
        "generated_at": datetime.now(timezone.utc),
        "metrics": {
            "source_rows": int(len(clean_df)),
            "unique_products": int(clean_df["product_id"].nunique()),
            "unique_stores": int(clean_df["store_id"].nunique()),
            "unique_dates": int(clean_df["date"].nunique()),
            "latest_snapshot_date": latest_date.strftime("%Y-%m-%d"),
            "latest_snapshot_inventory_total": int(latest["inventory_level"].sum()),
            "latest_snapshot_units_sold_total": int(latest["units_sold"].sum()),
            "store_product_pairs_recommended_for_restock": int(low_or_restock)
        },
        "batch_id": batch_id,
        "notes": (
            "Restock recommendation is a project simulation using configurable "
            "lead-time and safety-stock assumptions; not supplier-confirmed data."
        )
    }


def main() -> int:
    started = datetime.now(timezone.utc)
    start_clock = time.monotonic()
    batch_id = "retail-etl-" + uuid.uuid4().hex
    mongo_db = None
    log_created = False
    records_read = 0
    records_loaded = 0

    try:
        cfg = load_config()
        print("=== RETAIL INVENTORY ETL START ===")
        print("Batch ID:", batch_id)

        # Read and validate all source files first.
        dimensions = {
            table: read_csv_required(DATA_NORMALIZED / filename)
            for table, filename in DIMENSION_FILES.items()
        }
        fact_df = read_csv_required(DATA_NORMALIZED / "fact_inventory_daily.csv")
        clean_df = read_csv_required(DATA_CLEANED)

        expected_fact_cols = {
            "date_id", "store_id", "product_id", "category_id", "region_id",
            "weather_id", "seasonality_id", "inventory_level", "units_sold",
            "units_ordered", "demand_forecast", "price", "discount",
            "holiday_promotion", "competitor_pricing", "demand_forecast_status"
        }
        if not expected_fact_cols.issubset(set(fact_df.columns)):
            raise ValueError("Kolom fact_inventory_daily.csv tidak sesuai struktur ETL.")

        if len(fact_df) != 73100:
            raise ValueError(f"Jumlah fact rows tidak sesuai target 73.100: ditemukan {len(fact_df)}.")

        duplicate_count = int(fact_df.duplicated(["date_id", "store_id", "product_id"]).sum())
        if duplicate_count:
            raise ValueError(f"Ditemukan {duplicate_count} duplikasi kunci fact.")

        if len(clean_df) != len(fact_df):
            raise ValueError("Jumlah baris cleaned CSV tidak sama dengan fact CSV.")

        negative_forecast_remaining = int((fact_df["demand_forecast"] < 0).sum())
        if negative_forecast_remaining:
            raise ValueError("Masih terdapat demand_forecast negatif pada fact CSV.")

        records_read = len(fact_df)
        print(f"Validasi file lokal berhasil: {records_read:,} baris fact.")

        # Connect to services.
        supabase = create_client(cfg["supabase_url"], cfg["supabase_key"])
        mongo_client = MongoClient(cfg["mongodb_uri"], serverSelectionTimeoutMS=15000)
        mongo_client.admin.command("ping")
        mongo_db = mongo_client[cfg["mongodb_database"]]
        require_mongo_collections(mongo_db)
        ensure_mongo_indexes(mongo_db)

        # Remove only known sample documents from previous JSON import.
        for collection_name in [
            "inventory_logs", "stock_movements", "restock_logs",
            "analytics_logs", "etl_logs"
        ]:
            mongo_db[collection_name].delete_many({"is_sample": True})

        # Create ETL log at start.
        mongo_db.etl_logs.update_one(
            {"batch_id": batch_id},
            {"$set": {
                "batch_id": batch_id,
                "source_file": "retail_inventory_cleaned.csv",
                "status": "RUNNING",
                "started_at": started,
                "records_read": records_read,
                "records_loaded": 0,
                "records_rejected": 0
            }},
            upsert=True
        )
        log_created = True

        # Load dimensions before fact table (FK order).
        print("\n--- LOAD SUPABASE DIMENSIONS ---")
        dimension_conflicts = {
            "dim_date": "date_id",
            "dim_store": "store_id",
            "dim_product": "product_id",
            "dim_category": "category_id",
            "dim_region": "region_id",
            "dim_weather_condition": "weather_id",
            "dim_seasonality": "seasonality_id"
        }
        for table, df in dimensions.items():
            rows = records_from_df(df)
            upsert_supabase(supabase, table, rows, dimension_conflicts[table])

        # Prepare fact records; convert 0/1 to boolean and NaN forecast to JSON null.
        fact_df["holiday_promotion"] = fact_df["holiday_promotion"].astype(int).astype(bool)
        fact_rows = records_from_df(fact_df)
        print("\n--- LOAD SUPABASE FACT ---")
        upsert_supabase(
            supabase,
            "fact_inventory_daily",
            fact_rows,
            "date_id,store_id,product_id"
        )

        # Load all 73,100 daily snapshots to MongoDB.
        print("\n--- LOAD MONGODB INVENTORY SNAPSHOTS ---")
        mongo_docs = make_mongo_inventory_docs(clean_df, batch_id)
        upsert_mongo_inventory(mongo_db, mongo_docs)

        # Generate explicit, assumption-based restock recommendations.
        print("\n--- GENERATE RESTOCK RECOMMENDATIONS ---")
        restock_docs = create_restock_recommendations(
            clean_df,
            batch_id,
            cfg["lead_time_days"],
            cfg["safety_stock_days"],
            cfg["lookback_days"]
        )
        insert_mongo_documents(mongo_db, "restock_logs", restock_docs)
        print(f"  MongoDB restock_logs: {len(restock_docs):,} recommendations")

        # Save a compact analytics summary.
        analytics_doc = build_analytics_doc(clean_df, restock_docs, batch_id)
        insert_mongo_documents(mongo_db, "analytics_logs", [analytics_doc])
        print("  MongoDB analytics_logs: 1 summary document")

        duration = time.monotonic() - start_clock
        mongo_db.etl_logs.update_one(
            {"batch_id": batch_id},
            {"$set": {
                "status": "SUCCESS",
                "finished_at": datetime.now(timezone.utc),
                "duration_seconds": round(duration, 2),
                "records_read": records_read,
                "records_loaded": len(mongo_docs),
                "records_rejected": 0
            }}
        )

        print("\n=== ETL SUCCESS ===")
        print("Batch ID:", batch_id)
        print("Supabase fact rows upserted:", f"{len(fact_rows):,}")
        print("MongoDB inventory snapshots upserted:", f"{len(mongo_docs):,}")
        print("MongoDB restock recommendations:", f"{len(restock_docs):,}")
        print("MongoDB analytics summaries: 1")
        print("stock_movements: tidak diisi (tidak ada transaksi aktual pada sumber CSV)")
        print("Duration:", round(duration, 2), "seconds")
        return 0

    except Exception as exc:
        print("\n=== ETL FAILED ===", file=sys.stderr)
        print(type(exc).__name__ + ":", str(exc), file=sys.stderr)

        if mongo_db is not None and log_created:
            try:
                mongo_db.etl_logs.update_one(
                    {"batch_id": batch_id},
                    {"$set": {
                        "status": "FAILED",
                        "finished_at": datetime.now(timezone.utc),
                        "duration_seconds": round(time.monotonic() - start_clock, 2),
                        "records_read": records_read,
                        "records_loaded": records_loaded,
                        "records_rejected": 0,
                        "error_message": str(exc)[:1500]
                    }}
                )
            except Exception as log_exc:
                print("Gagal memperbarui etl_logs:", log_exc, file=sys.stderr)
        return 1

    finally:
        try:
            if "mongo_client" in locals():
                mongo_client.close()
        except Exception:
            pass


if __name__ == "__main__":
    raise SystemExit(main())
