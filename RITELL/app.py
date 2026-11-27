from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.data_loader import load_dashboard_data
from dashboard.components import (
    info_card,
    inject_theme,
    render_callout,
    render_header,
    render_intro_spotlight,
    render_quick_guide,
    render_section_label,
)
from dashboard.charts import (
    apply_chart_style,
    daily_sales_trend,
    inventory_by_category,
    inventory_by_store,
    product_ranking,
    restock_status_chart,
    sales_by_category,
)

st.set_page_config(
    page_title="Analitik Persediaan Ritel",
    page_icon="📦",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_theme()


def fmt_number(value) -> str:
    try:
        return f"{int(round(float(value))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return "0"


def filtered_frame(frame, stores, categories):
    if frame.empty:
        return frame.copy()
    result = frame.copy()
    if stores:
        result = result[result["store_id"].astype(str).isin(stores)]
    if categories and "category" in result.columns:
        result = result[result["category"].astype(str).isin(categories)]
    return result


def csv_bytes(frame: pd.DataFrame) -> bytes:
    return frame.to_csv(index=False).encode("utf-8-sig")


@st.cache_data(ttl=300, show_spinner=False)
def get_dashboard_data():
    return load_dashboard_data()


with st.spinner("Menghubungkan dashboard ke Supabase dan MongoDB..."):
    try:
        data = get_dashboard_data()
    except Exception as exc:
        st.error(f"Dashboard gagal memuat data: {type(exc).__name__}: {exc}")
        st.stop()

fact_all = data["fact"].copy()
inventory_all = data["inventory"].copy()
restock_all = data["restock"].copy()

if fact_all.empty:
    st.error("Data fakta masih kosong. Jalankan ETL terlebih dahulu.")
    st.stop()

fact_all["date"] = pd.to_datetime(fact_all["date"], errors="coerce")
fact_all = fact_all.dropna(subset=["date"]).copy()

with st.sidebar:
    st.markdown("## 📦 RITEL INSIGHT")
    st.caption("Dashboard persediaan berbasis Supabase + MongoDB")
    st.divider()
    page = st.radio(
        "Pilih halaman",
        [
            "Ringkasan",
            "Persediaan",
            "Penjualan",
            "Saran Tambah Stok",
            "Kualitas Data & ETL",
        ],
        index=0,
    )
    st.divider()
    st.markdown("### Filter analisis")

    min_date = fact_all["date"].min().date()
    max_date = fact_all["date"].max().date()
    date_range = st.date_input(
        "Periode penjualan",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        help="Filter ini memengaruhi analisis penjualan. Data stok memakai snapshot terbaru.",
    )
    if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
        date_start, date_end = date_range
    else:
        date_start = date_end = date_range

    store_options = sorted(fact_all["store_id"].dropna().astype(str).unique().tolist())
    category_options = sorted(fact_all["category"].dropna().astype(str).unique().tolist())

    selected_stores = st.multiselect("Toko", store_options, default=store_options)
    selected_categories = st.multiselect("Kategori", category_options, default=category_options)
    overstock_threshold = st.slider("Batas stok berlebih (hari)", 15, 120, 30, 5)
    st.divider()
    if st.button("↻ Muat ulang data", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    st.caption("Data diperbarui dari cache setiap 5 menit.")

fact_filtered = fact_all[fact_all["date"].dt.date.between(date_start, date_end)].copy()
fact_filtered = filtered_frame(fact_filtered, selected_stores, selected_categories)
inventory_filtered = filtered_frame(inventory_all, selected_stores, selected_categories)

restock_filtered = restock_all.copy()
if not restock_filtered.empty:
    if selected_stores:
        restock_filtered = restock_filtered[restock_filtered["store_id"].astype(str).isin(selected_stores)]
    if not inventory_all.empty and "category" in inventory_all.columns:
        product_category = (
            inventory_all[["store_id", "product_id", "category"]]
            .dropna(subset=["store_id", "product_id"])
            .drop_duplicates(["store_id", "product_id"])
        )
        restock_filtered = restock_filtered.merge(
            product_category,
            on=["store_id", "product_id"],
            how="left",
            validate="one_to_one",
        )
        if selected_categories:
            restock_filtered = restock_filtered[restock_filtered["category"].astype(str).isin(selected_categories)]

coverage = pd.DataFrame()
if not restock_filtered.empty:
    coverage = restock_filtered.copy()
    coverage["average_daily_sales"] = pd.to_numeric(coverage["average_daily_sales"], errors="coerce").fillna(0)
    coverage["current_stock"] = pd.to_numeric(coverage["current_stock"], errors="coerce").fillna(0)
    coverage["stock_cover_days"] = pd.NA
    positive_sales = coverage["average_daily_sales"] > 0
    coverage.loc[positive_sales, "stock_cover_days"] = (
        coverage.loc[positive_sales, "current_stock"] / coverage.loc[positive_sales, "average_daily_sales"]
    )
    coverage["stock_cover_days"] = pd.to_numeric(coverage["stock_cover_days"], errors="coerce")

recommended_pairs = (
    restock_filtered[restock_filtered["status"].astype(str).eq("RECOMMENDED")]
    if not restock_filtered.empty else pd.DataFrame()
)
overstock_pairs = (
    coverage[coverage["stock_cover_days"] > overstock_threshold]
    if not coverage.empty else pd.DataFrame()
)

total_products = inventory_filtered["product_id"].nunique() if not inventory_filtered.empty else 0
total_stores = inventory_filtered["store_id"].nunique() if not inventory_filtered.empty else 0
total_inventory = inventory_filtered["inventory_level"].sum() if not inventory_filtered.empty else 0
total_units_sold = fact_filtered["units_sold"].sum() if not fact_filtered.empty else 0
low_stock_pairs = len(recommended_pairs)
overstock_products = overstock_pairs["product_id"].nunique() if not overstock_pairs.empty else 0

latest_etl = data.get("latest_etl") or {}
etl_status = str(latest_etl.get("status", "Belum ada log"))
latest_stock_date = inventory_all["date"].max() if not inventory_all.empty and "date" in inventory_all.columns else pd.NaT
latest_stock_text = latest_stock_date.strftime("%d %b %Y") if pd.notna(latest_stock_date) else "Tidak tersedia"

page_descriptions = {
    "Ringkasan": "Halaman awal untuk memahami dashboard secara cepat. Di sini kamu bisa melihat tujuan dashboard, kondisi stok saat ini, dan bagian mana yang perlu diperhatikan terlebih dahulu.",
    "Persediaan": "Analisis stok terbaru berdasarkan snapshot inventory pada tiap toko dan kategori produk.",
    "Penjualan": "Analisis performa penjualan berdasarkan periode, produk, dan kategori yang dipilih.",
    "Saran Tambah Stok": "Rekomendasi penambahan stok yang dihasilkan dari data penjualan dan stok terbaru.",
    "Kualitas Data & ETL": "Monitoring kualitas dataset serta status proses ETL untuk memastikan data layak dianalisis.",
}

render_header(page, page_descriptions[page], etl_status, latest_stock_text)

if page == "Ringkasan":
    render_intro_spotlight(
        "Mulai dari sini agar dashboard tidak terasa membingungkan.",
        "Dashboard ini membantu melihat kondisi stok, performa penjualan, dan rekomendasi penambahan stok. Kalau baru pertama kali membuka web ini, baca panduan singkat di bawah, lalu fokuslah pada kartu ringkasan dan tabel prioritas stok terlebih dahulu.",
    )
    render_quick_guide()

    intro_cols = st.columns(3)
    with intro_cols[0]:
        info_card("🧭", "Apa isi dashboard ini?", "Ada lima halaman utama: ringkasan, persediaan, penjualan, saran tambah stok, dan kualitas data. Masing-masing punya fokus yang berbeda.")
    with intro_cols[1]:
        info_card("📌", "Apa yang perlu dilihat dulu?", "Lihat total stok, total unit terjual, jumlah produk yang perlu tambah stok, lalu periksa tabel prioritas di bagian bawah.")
    with intro_cols[2]:
        info_card("✨", "Bagaimana cara membacanya?", "Gunakan filter di sidebar. Setelah itu, pakai menu kiri untuk berpindah ke analisis yang lebih rinci sesuai kebutuhan presentasi.")

    render_callout(
        f"Pada filter saat ini, sistem menemukan <b>{fmt_number(low_stock_pairs)}</b> pasangan toko-produk yang perlu perhatian, dengan total stok <b>{fmt_number(total_inventory)}</b> unit dan total penjualan <b>{fmt_number(total_units_sold)}</b> unit pada periode terpilih."
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric("Produk terpantau", fmt_number(total_products), help="Jumlah produk unik pada filter yang dipilih.")
    with c2:
        st.metric("Total stok", fmt_number(total_inventory), help="Jumlah stok snapshot terbaru.")
    with c3:
        st.metric("Unit terjual", fmt_number(total_units_sold), help="Akumulasi unit terjual pada periode yang dipilih.")
    with c4:
        st.metric("Perlu tambah stok", fmt_number(low_stock_pairs), help="Jumlah pasangan toko-produk dengan status perlu tambah stok.")

    tabs = st.tabs(["Sorotan utama", "Panduan baca", "Database & ETL"])

    with tabs[0]:
        top_left, top_right = st.columns([1.35, 1])
        with top_left:
            if not fact_filtered.empty:
                st.plotly_chart(daily_sales_trend(fact_filtered), use_container_width=True)
            else:
                st.info("Tidak ada data penjualan untuk filter ini.")
        with top_right:
            if not restock_filtered.empty:
                st.plotly_chart(restock_status_chart(restock_filtered), use_container_width=True)
            else:
                st.info("Belum ada data saran tambah stok.")

        bottom_left, bottom_right = st.columns(2)
        with bottom_left:
            if not inventory_filtered.empty:
                st.plotly_chart(inventory_by_category(inventory_filtered), use_container_width=True)
            else:
                st.info("Tidak ada data stok untuk filter ini.")
        with bottom_right:
            if not inventory_filtered.empty:
                st.plotly_chart(inventory_by_store(inventory_filtered), use_container_width=True)
            else:
                st.info("Tidak ada data stok per toko untuk filter ini.")

        render_section_label("Prioritas utama")
        if not recommended_pairs.empty:
            preview = recommended_pairs.sort_values("recommended_quantity", ascending=False).head(10).copy()
            show_cols = [c for c in ["store_id", "product_id", "current_stock", "average_daily_sales", "recommended_quantity", "status"] if c in preview.columns]
            preview = preview.rename(columns={
                "store_id": "Toko",
                "product_id": "Produk",
                "current_stock": "Stok saat ini",
                "average_daily_sales": "Rata-rata penjualan harian",
                "recommended_quantity": "Saran jumlah tambah",
                "status": "Status",
            })
            st.dataframe(preview.rename(columns={col: col for col in preview.columns}), use_container_width=True, hide_index=True, height=360)
        else:
            st.success("Tidak ada produk yang perlu ditambah pada filter ini.")

    with tabs[1]:
        st.markdown("#### Hal yang paling penting untuk dipahami")
        render_callout("<b>Total stok</b> menunjukkan stok terbaru yang tersedia. <b>Unit terjual</b> menunjukkan penjualan selama periode yang dipilih. <b>Perlu tambah stok</b> berarti produk kemungkinan akan kekurangan stok berdasarkan perhitungan ETL.")
        e1, e2 = st.columns(2)
        with e1:
            with st.expander("Apa arti 'Saran Tambah Stok'?", expanded=True):
                st.write("Halaman ini berisi rekomendasi produk yang sebaiknya ditambah. Nilainya dihitung dari rata-rata penjualan, stok saat ini, lead time, dan safety stock yang diset pada ETL.")
            with st.expander("Apa perbedaan halaman Ringkasan dan Persediaan?"):
                st.write("Ringkasan membantu melihat gambaran besar dengan cepat. Halaman Persediaan dipakai saat kamu ingin melihat stok lebih detail per kategori, toko, atau produk.")
        with e2:
            with st.expander("Kenapa ada halaman Kualitas Data & ETL?"):
                st.write("Karena proyek ini dinilai bukan hanya dari visualisasi, tetapi juga dari kualitas data, proses ETL, dan integrasi database hibrida.")
            with st.expander("Apa arti stok berlebih?"):
                st.write("Stok berlebih berarti persediaan diperkirakan masih mencukupi melebihi batas hari yang kamu tentukan di sidebar.")

    with tabs[2]:
        counts = data["collection_counts"]
        d1, d2, d3, d4 = st.columns(4)
        with d1:
            st.metric("Baris fakta", fmt_number(len(fact_all)))
        with d2:
            st.metric("Snapshot MongoDB", fmt_number(counts.get("inventory_logs", 0)))
        with d3:
            st.metric("Toko terpilih", fmt_number(total_stores))
        with d4:
            st.metric("Produk stok berlebih", fmt_number(overstock_products))
        st.caption("Tab ini membantu menjelaskan bahwa dashboard dibangun di atas Supabase dan MongoDB, bukan sekadar visualisasi biasa.")

elif page == "Persediaan":
    if inventory_filtered.empty:
        st.info("Data persediaan belum tersedia untuk filter yang dipilih.")
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Total stok", fmt_number(total_inventory))
        with c2:
            st.metric("Produk unik", fmt_number(total_products))
        with c3:
            st.metric("Toko aktif", fmt_number(total_stores))

        left, right = st.columns(2)
        with left:
            st.plotly_chart(inventory_by_category(inventory_filtered), use_container_width=True)
        with right:
            st.plotly_chart(inventory_by_store(inventory_filtered), use_container_width=True)

        low_high_left, low_high_right = st.columns(2)
        with low_high_left:
            st.plotly_chart(product_ranking(inventory_filtered, "inventory_level", "10 produk dengan stok tertinggi", ascending=False), use_container_width=True)
        with low_high_right:
            st.plotly_chart(product_ranking(inventory_filtered, "inventory_level", "10 produk dengan stok terendah", ascending=True), use_container_width=True)

        display = inventory_filtered.sort_values("inventory_level", ascending=True).copy()
        display_columns = [c for c in ["date", "store_id", "product_id", "category", "region", "inventory_level", "units_sold", "units_ordered"] if c in display.columns]
        display = display[display_columns].rename(columns={
            "date": "Tanggal",
            "store_id": "Toko",
            "product_id": "Produk",
            "category": "Kategori",
            "region": "Wilayah",
            "inventory_level": "Jumlah stok",
            "units_sold": "Unit terjual",
            "units_ordered": "Unit dipesan",
        })
        st.dataframe(display, use_container_width=True, hide_index=True, height=430)
        st.download_button("⬇ Unduh data persediaan (CSV)", data=csv_bytes(display), file_name="persediaan_terbaru.csv", mime="text/csv")

elif page == "Penjualan":
    if fact_filtered.empty:
        st.info("Tidak ada data penjualan untuk filter yang dipilih.")
    else:
        st.plotly_chart(daily_sales_trend(fact_filtered), use_container_width=True)
        left, right = st.columns(2)
        with left:
            st.plotly_chart(product_ranking(fact_filtered, "units_sold", "10 produk paling laris", ascending=False), use_container_width=True)
        with right:
            st.plotly_chart(product_ranking(fact_filtered, "units_sold", "10 produk paling sedikit terjual", ascending=True), use_container_width=True)
        left2, right2 = st.columns([1.1, 0.9])
        with left2:
            sales_summary = fact_filtered.groupby("product_id", as_index=False).agg(
                units_sold=("units_sold", "sum"),
                average_daily_sales=("units_sold", "mean"),
                observation_days=("date", "nunique"),
            ).sort_values("units_sold", ascending=False)
            sales_summary["average_daily_sales"] = sales_summary["average_daily_sales"].round(2)
            st.dataframe(
                sales_summary.rename(columns={
                    "product_id": "Produk",
                    "units_sold": "Total unit terjual",
                    "average_daily_sales": "Rata-rata penjualan harian",
                    "observation_days": "Jumlah hari observasi",
                }),
                use_container_width=True,
                hide_index=True,
                height=380,
            )
        with right2:
            st.plotly_chart(sales_by_category(fact_filtered), use_container_width=True)
        st.download_button("⬇ Unduh ringkasan penjualan (CSV)", data=csv_bytes(sales_summary), file_name="ringkasan_penjualan.csv", mime="text/csv")

        if "demand_forecast" in fact_filtered.columns:
            forecast_valid = fact_filtered.dropna(subset=["demand_forecast"]).copy()
            if not forecast_valid.empty:
                forecast_summary = forecast_valid.groupby("date", as_index=False).agg(actual_sales=("units_sold", "sum"), demand_forecast=("demand_forecast", "sum")).sort_values("date")
                forecast_long = forecast_summary.melt(id_vars="date", value_vars=["actual_sales", "demand_forecast"], var_name="metric", value_name="units")
                forecast_long["metric"] = forecast_long["metric"].map({"actual_sales": "Penjualan aktual", "demand_forecast": "Perkiraan permintaan"})
                fig = px.line(forecast_long, x="date", y="units", color="metric", title="Penjualan aktual vs perkiraan permintaan", labels={"date": "Tanggal", "units": "Jumlah unit", "metric": "Keterangan"})
                fig.update_traces(mode="lines")
                apply_chart_style(fig, 340)
                st.plotly_chart(fig, use_container_width=True)

elif page == "Saran Tambah Stok":
    latest_restock = data.get("latest_restock") or {}
    latest_run = latest_restock.get("run_id", "Belum tersedia")
    generated_at = latest_restock.get("generated_at", "Belum tersedia")
    render_callout(f"Batch rekomendasi terakhir: <b>{latest_run}</b><br>Waktu pembuatan: <b>{generated_at}</b>")

    if restock_filtered.empty:
        st.info("Belum ada rekomendasi stok untuk filter yang dipilih.")
    else:
        recommended = restock_filtered[restock_filtered["status"].astype(str).eq("RECOMMENDED")]
        total_recommended_qty = pd.to_numeric(restock_filtered["recommended_quantity"], errors="coerce").fillna(0).sum()
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Pasangan dianalisis", fmt_number(len(restock_filtered)))
        with c2:
            st.metric("Perlu tambah stok", fmt_number(len(recommended)))
        with c3:
            st.metric("Total saran tambah", fmt_number(total_recommended_qty))

        left, right = st.columns([0.95, 1.05])
        with left:
            st.plotly_chart(restock_status_chart(restock_filtered), use_container_width=True)
        with right:
            with st.expander("Penjelasan cara hitung rekomendasi", expanded=True):
                st.write("Rekomendasi didasarkan pada rata-rata penjualan 30 hari, lead time 7 hari, dan safety stock 2 hari. Nilai ini merupakan asumsi proyek untuk simulasi restock.")
                st.write("Tabel di bawah menunjukkan produk mana yang diperkirakan butuh tambahan stok lebih dulu.")

        only_recommended = st.toggle("Tampilkan hanya yang perlu tambah stok", value=True)
        table = recommended.copy() if only_recommended else restock_filtered.copy()
        if not table.empty:
            avg = pd.to_numeric(table["average_daily_sales"], errors="coerce").replace(0, pd.NA)
            stock = pd.to_numeric(table["current_stock"], errors="coerce").fillna(0)
            table["stock_cover_days"] = (stock / avg).round(1)
            shown = [column for column in ["store_id", "product_id", "current_stock", "average_daily_sales", "stock_cover_days", "recommended_quantity", "status", "calculation_method"] if column in table.columns]
            table = table[shown].sort_values("recommended_quantity", ascending=False).rename(columns={
                "store_id": "Toko",
                "product_id": "Produk",
                "current_stock": "Stok saat ini",
                "average_daily_sales": "Rata-rata penjualan harian",
                "stock_cover_days": "Perkiraan stok bertahan (hari)",
                "recommended_quantity": "Saran jumlah tambah",
                "status": "Status",
                "calculation_method": "Metode perhitungan",
            })
            st.dataframe(table, use_container_width=True, hide_index=True, height=470)
            st.download_button("⬇ Unduh rekomendasi stok (CSV)", data=csv_bytes(table), file_name="saran_tambah_stok.csv", mime="text/csv")

elif page == "Kualitas Data & ETL":
    counts = data["collection_counts"]
    dimension_sizes = {
        "dim_date": 731,
        "dim_store": 5,
        "dim_product": 20,
        "dim_category": 5,
        "dim_region": 4,
        "dim_weather_condition": 4,
        "dim_seasonality": 4,
    }

    quality_rows = []
    mapping = {
        "dim_date": ("date_id", fact_all["date_id"].nunique()),
        "dim_store": ("store_id", fact_all["store_id"].nunique()),
        "dim_product": ("product_id", fact_all["product_id"].nunique()),
        "dim_category": ("category_id", fact_all["category_id"].nunique()),
        "dim_region": ("region_id", fact_all["region_id"].nunique()),
        "dim_weather_condition": ("weather_id", fact_all["weather_id"].nunique()),
        "dim_seasonality": ("seasonality_id", fact_all["seasonality_id"].nunique()),
    }
    for table_name, expected in dimension_sizes.items():
        _, actual = mapping[table_name]
        quality_rows.append({
            "Tabel / dimensi": table_name,
            "Jumlah seharusnya": expected,
            "Jumlah aktual": int(actual),
            "Status": "Sesuai" if int(actual) == expected else "Perlu cek",
        })
    quality_rows.append({
        "Tabel / dimensi": "fact_inventory_daily",
        "Jumlah seharusnya": 73100,
        "Jumlah aktual": int(len(fact_all)),
        "Status": "Sesuai" if len(fact_all) == 73100 else "Perlu cek",
    })

    q1, q2, q3, q4 = st.columns(4)
    duplicate_count = int(fact_all.duplicated(["date_id", "store_id", "product_id"]).sum())
    missing_date = int(fact_all["date"].isna().sum())
    missing_forecast = int(fact_all["demand_forecast"].isna().sum())
    negative_forecast = int((fact_all["demand_forecast"].dropna() < 0).sum())
    with q1:
        st.metric("Baris fakta", fmt_number(len(fact_all)))
    with q2:
        st.metric("Data duplikat", fmt_number(duplicate_count))
    with q3:
        st.metric("Forecast kosong", fmt_number(missing_forecast))
    with q4:
        st.metric("Forecast negatif", fmt_number(negative_forecast))

    left, right = st.columns([1.15, 0.85])
    with left:
        st.dataframe(pd.DataFrame(quality_rows), use_container_width=True, hide_index=True, height=340)
    with right:
        mongo_rows = [{"Collection": name, "Documents": count} for name, count in counts.items()]
        st.dataframe(pd.DataFrame(mongo_rows), use_container_width=True, hide_index=True, height=340)

    latest_etl = data.get("latest_etl") or {}
    if latest_etl:
        etl_display = {
            "Batch ID": latest_etl.get("batch_id", "-"),
            "Source file": latest_etl.get("source_file", "-"),
            "Status": latest_etl.get("status", "-"),
            "Started at": latest_etl.get("started_at", "-"),
            "Finished at": latest_etl.get("finished_at", "-"),
            "Duration (seconds)": latest_etl.get("duration_seconds", "-"),
            "Records read": latest_etl.get("records_read", "-"),
            "Records loaded": latest_etl.get("records_loaded", "-"),
            "Records rejected": latest_etl.get("records_rejected", "-"),
        }
        st.dataframe(pd.DataFrame([{"Parameter": k, "Value": v} for k, v in etl_display.items()]), use_container_width=True, hide_index=True)
        if latest_etl.get("error_message"):
            st.error(f"ETL error: {latest_etl['error_message']}")
    st.caption(f"Rentang tanggal dataset: {fact_all['date'].min():%d %b %Y} – {fact_all['date'].max():%d %b %Y}. Date yang tidak terpetakan: {fmt_number(missing_date)}.")

st.divider()
st.markdown(
    """
    <div style="display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;">
      <span class="footer-note">Analitik Persediaan Ritel · Dashboard Kelompok MSBD</span>
      <span class="footer-note">Python · Streamlit · Plotly · Supabase · MongoDB</span>
    </div>
    """,
    unsafe_allow_html=True,
)
