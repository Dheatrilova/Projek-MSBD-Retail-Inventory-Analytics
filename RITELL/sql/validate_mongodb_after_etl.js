// Jalankan di mongosh setelah ETL selesai:
use retail_inventory

db.inventory_logs.countDocuments()
db.restock_logs.countDocuments()
db.analytics_logs.countDocuments()
db.etl_logs.countDocuments()
db.stock_movements.countDocuments()

// Harusnya tidak ada sample yang tersisa:
db.inventory_logs.countDocuments({ is_sample: true })

// Periksa contoh snapshot:
db.inventory_logs.findOne()

// Periksa batch ETL terbaru:
db.etl_logs.find().sort({ started_at: -1 }).limit(3)

// Pastikan unique index tersedia:
db.inventory_logs.getIndexes()
