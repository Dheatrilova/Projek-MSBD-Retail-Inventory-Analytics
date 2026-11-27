import sys
import time
import subprocess

from pathlib import Path
from datetime import datetime

import schedule


# =====================================
# KONFIGURASI
# =====================================

ROOT = Path(__file__).resolve().parent

PIPELINE_FILE = ROOT / "etl" / "pipeline.py"

INTERVAL_MINUTES = 5


# =====================================
# MENJALANKAN ETL
# =====================================

def run_etl():

    start_time = datetime.now().astimezone()

    print("\n" + "=" * 55)
    print("RETAIL INVENTORY AUTOMATED ETL")
    print("=" * 55)

    print("Waktu mulai:", start_time.strftime(
        "%Y-%m-%d %H:%M:%S"
    ))

    print("Menjalankan pipeline.py...")

    try:

        result = subprocess.run(
            [sys.executable, str(PIPELINE_FILE)],
            cwd=ROOT,
            check=False
        )

        end_time = datetime.now().astimezone()

        if result.returncode == 0:

            print("\n[ETL SUCCESS]")
            print("Pipeline berhasil dijalankan.")

        else:

            print("\n[ETL FAILED]")
            print("Exit code:", result.returncode)

        print(
            "Waktu selesai:",
            end_time.strftime("%Y-%m-%d %H:%M:%S")
        )

    except Exception as error:

        print("\n[ERROR SCHEDULER]")
        print(str(error))


# =====================================
# MAIN SCHEDULER
# =====================================

def main():

    if not PIPELINE_FILE.exists():
        raise FileNotFoundError(
            f"Pipeline tidak ditemukan: {PIPELINE_FILE}"
        )

    print("=" * 55)
    print("RETAIL INVENTORY ETL SCHEDULER")
    print("=" * 55)

    print("Interval:", INTERVAL_MINUTES, "menit")
    print("Mode: Sequential - No Overlapping")
    print("Tekan CTRL + C untuk menghentikan scheduler.")

    # ETL pertama langsung dijalankan
    run_etl()

    # Jadwalkan pengulangan
    schedule.every(INTERVAL_MINUTES).minutes.do(run_etl)

    print("\nScheduler aktif.")
    print("ETL berikutnya dijadwalkan 5 menit setelah")
    print("proses ETL sebelumnya selesai.")

    try:

        while True:

            schedule.run_pending()

            time.sleep(1)

    except KeyboardInterrupt:

        print("\nScheduler dihentikan oleh pengguna.")
        print("Program selesai.")


if __name__ == "__main__":
    main()