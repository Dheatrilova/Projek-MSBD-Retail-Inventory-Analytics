import os
import math
import pandas as pd

from pathlib import Path
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient, UpdateOne


# ======================================
# 1. KONFIGURASI
# ======================================

ROOT = Path(__file__).resolve().parent

load_dotenv(ROOT / ".env")

MONGODB_URI = os.getenv("MONGODB_URI")
DATABASE_NAME = os.getenv(
    "MONGODB_DATABASE",
    "retail_inventory"
)

CSV_PATH = (
    ROOT / "data" / "cleaned" /
    "retail_inventory_cleaned.csv"
)

BATCH_SIZE = 1000


# ======================================
# 2. MEMBACA DATASET
# ======================================

print("MEMULAI STOCK MOVEMENTS ETL")

if not CSV_PATH.exists():
    raise FileNotFoundError(
        f"Dataset tidak ditemukan: {CSV_PATH}"
    )

df = pd.read_csv(CSV_PATH)

print("Jumlah data:", len(df))

required_columns = [
    "date",
    "store_id",
    "product_id",
    "inventory_level",
    "units_sold",
    "units_ordered"
]

missing = [
    col for col in required_columns
    if col not in df.columns
]

if missing:
    raise ValueError(
        f"Kolom tidak ditemukan: {missing}"
    )

if len(df) != 73100:
    raise ValueError(
        f"Target 73.100 baris, ditemukan {len(df)}"
    )

if df.duplicated(
    ["date", "store_id", "product_id"]
).any():
    raise ValueError("Ditemukan data duplikat!")


# ======================================
# 3. KONEKSI MONGODB
# ======================================

client = MongoClient(
    MONGODB_URI,
    serverSelectionTimeoutMS=15000
)

client.admin.command("ping")

db = client[DATABASE_NAME]

collection = db["stock_movements"]

# Unique index untuk mencegah duplikasi
collection.create_index(
    [("movement_id", 1)],
    unique=True,
    name="uq_stock_movement_id"
)


# ======================================
# 4. MEMBERSIHKAN DATA CONTOH
# ======================================

collection.delete_many({
    "is_sample": True
})


# ======================================
# 5. TRANSFORMASI DATA
# ======================================

operations = []
processed = 0

created_at = datetime.now(timezone.utc)

for row in df.itertuples(index=False):

    date_value = pd.to_datetime(
        row.date
    ).to_pydatetime()

    if date_value.tzinfo is None:
        date_value = date_value.replace(
            tzinfo=timezone.utc
        )

    movement_id = (
        f"daily-{date_value.strftime('%Y%m%d')}-"
        f"{row.store_id}-{row.product_id}"
    )

    document = {

        "movement_id": movement_id,

        "date": date_value,

        "store_id": str(row.store_id),

        "product_id": str(row.product_id),

        "movement_type": "DAILY_ACTIVITY_SUMMARY",

        "inventory_level": int(
            row.inventory_level
        ),

        "units_sold": int(
            row.units_sold
        ),

        "units_ordered": int(
            row.units_ordered
        ),

        "data_origin": "DERIVED_FROM_KAGGLE",

        "interpretation": {
            "units_sold": "Reported daily sales quantity",
            "units_ordered": (
                "Reported ordered quantity; "
                "not confirmed as received stock"
            ),
            "inventory_level": (
                "Reported inventory snapshot; "
                "not calculated from movement transactions"
            )
        },

        "source": {
            "dataset": "Kaggle Retail Inventory",
            "file": "retail_inventory_cleaned.csv"
        },

        "created_at": created_at

    }

    operations.append(
        UpdateOne(
            {"movement_id": movement_id},
            {"$set": document},
            upsert=True
        )
    )

    if len(operations) >= BATCH_SIZE:

        collection.bulk_write(
            operations,
            ordered=False
        )

        processed += len(operations)

        print(
            f"Processed: {processed:,}/73,100"
        )

        operations = []


# ======================================
# 6. SIMPAN SISA DATA
# ======================================

if operations:

    collection.bulk_write(
        operations,
        ordered=False
    )

    processed += len(operations)


# ======================================
# 7. VALIDASI
# ======================================

total = collection.count_documents({})

print("\n================================")
print("STOCK MOVEMENTS ETL SUCCESS")
print("================================")

print("Data diproses:", processed)
print("Total dokumen:", total)

print(
    "Dokumen sumber turunan:",
    collection.count_documents({
        "data_origin": "DERIVED_FROM_KAGGLE"
    })
)

client.close()