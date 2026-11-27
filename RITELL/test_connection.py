import os
from pathlib import Path
from dotenv import load_dotenv
from supabase import create_client
from pymongo import MongoClient

# Membaca konfigurasi
load_dotenv(Path(__file__).resolve().parent / ".env")

print("=" * 45)
print("RETAIL INVENTORY - CONNECTION TEST")
print("=" * 45)


try:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not url or not key:
        raise ValueError("SUPABASE_URL atau Secret Key belum diisi.")

    supabase = create_client(url, key)

    result = (
        supabase.table("dim_date")
        .select("date_id")
        .limit(1)
        .execute()
    )

    print("\n[BERHASIL] SUPABASE TERHUBUNG")
    print("Tabel dim_date dapat diakses.")

except Exception as e:
    print("\n[GAGAL] SUPABASE")
    print("Keterangan:", str(e))


client = None

try:
    uri = os.getenv("MONGODB_URI")
    database_name = os.getenv(
        "MONGODB_DATABASE",
        "retail_inventory"
    )

    if not uri:
        raise ValueError("MONGODB_URI belum diisi.")

    client = MongoClient(
        uri,
        serverSelectionTimeoutMS=10000
    )

    client.admin.command("ping")

    db = client[database_name]

    print("\n[BERHASIL] MONGODB TERHUBUNG")
    print("Database:", database_name)

    print("\nJumlah dokumen setiap collection:")

    for name in [
        "inventory_logs",
        "stock_movements",
        "restock_logs",
        "analytics_logs",
        "etl_logs"
    ]:
        count = db[name].count_documents({})
        print(f"{name}: {count}")

except Exception as e:
    print("\n[GAGAL] MONGODB")
    print("Keterangan:", str(e))

finally:
    if client:
        client.close()

print("\n" + "=" * 45)
print("PENGUJIAN SELESAI")
print("=" * 45)