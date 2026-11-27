-- Jalankan setelah Python ETL selesai.
-- 1. Jumlah baris setiap tabel
SELECT 'dim_date' AS table_name, COUNT(*) AS row_count FROM public.dim_date
UNION ALL SELECT 'dim_store', COUNT(*) FROM public.dim_store
UNION ALL SELECT 'dim_product', COUNT(*) FROM public.dim_product
UNION ALL SELECT 'dim_category', COUNT(*) FROM public.dim_category
UNION ALL SELECT 'dim_region', COUNT(*) FROM public.dim_region
UNION ALL SELECT 'dim_weather_condition', COUNT(*) FROM public.dim_weather_condition
UNION ALL SELECT 'dim_seasonality', COUNT(*) FROM public.dim_seasonality
UNION ALL SELECT 'fact_inventory_daily', COUNT(*) FROM public.fact_inventory_daily
ORDER BY table_name;

-- 2. Cek duplikasi kunci fakta (hasil yang diharapkan: 0 baris)
SELECT date_id, store_id, product_id, COUNT(*) AS duplicate_count
FROM public.fact_inventory_daily
GROUP BY date_id, store_id, product_id
HAVING COUNT(*) > 1;

-- 3. Cek NULL pada kolom forecast (diharapkan sekitar 673 untuk data awal ini)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE demand_forecast IS NULL) AS forecast_null_count,
    COUNT(*) FILTER (WHERE demand_forecast < 0) AS negative_forecast_count
FROM public.fact_inventory_daily;

-- 4. Cek view dashboard
SELECT * FROM public.v_inventory_dashboard LIMIT 10;
