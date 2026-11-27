# Hybrid Database Retail Inventory

**Arsitektur Basis Data Hibrida untuk Analisis Persediaan dan Manajemen Stok Ritel Menggunakan MongoDB dan Supabase**

## 📌 Deskripsi Proyek

Hybrid Database Retail Inventory merupakan proyek pengembangan sistem analisis persediaan dan manajemen stok ritel dengan menerapkan arsitektur basis data hibrida yang mengintegrasikan **MongoDB** dan **Supabase**.

Proyek ini bertujuan membantu proses pengolahan, penyimpanan, dan analisis data persediaan agar informasi stok dapat disajikan secara lebih terstruktur dan mudah dipahami.

Sistem menggunakan proses **Extract, Transform, Load (ETL)** dengan Python dan Pandas untuk membaca, membersihkan, serta mengolah data dari dataset CSV sebelum menyimpannya ke basis data. Data yang telah diproses kemudian ditampilkan melalui dashboard interaktif.

## 🎯 Tujuan Proyek

1. Menerapkan arsitektur basis data hibrida menggunakan MongoDB dan Supabase.
2. Mengimplementasikan proses ETL untuk pengolahan data persediaan.
3. Mengintegrasikan data hasil pengolahan ke dalam basis data.
4. Menyajikan informasi persediaan melalui dashboard interaktif.
5. Membantu mengidentifikasi kondisi stok dan kebutuhan penambahan persediaan.

## ✨ Fitur Utama

- **Dashboard Persediaan:** Menampilkan ringkasan informasi dan indikator persediaan.
- **Analisis Stok:** Membantu memantau kondisi stok berdasarkan data yang tersedia.
- **Analisis Penjualan:** Menyajikan informasi penjualan untuk mendukung analisis persediaan.
- **Rekomendasi Penambahan Stok:** Memberikan informasi kebutuhan penambahan stok berdasarkan perhitungan sistem.
- **ETL Data Processing:** Melakukan ekstraksi, pembersihan, transformasi, dan pemuatan data.
- **Visualisasi Data:** Menampilkan informasi dalam bentuk grafik dan tabel interaktif.

## 🛠️ Teknologi yang Digunakan

| Teknologi | Kegunaan |
|---|---|
| Python | Bahasa pemrograman utama |
| Pandas | Pengolahan dan transformasi data |
| MongoDB | Penyimpanan data berbasis dokumen |
| Supabase | Basis data relasional berbasis PostgreSQL |
| Flask | Pengembangan aplikasi web |
| HTML | Struktur halaman web |
| CSS | Pengaturan tampilan |
| JavaScript | Interaksi pada dashboard |
| Plotly.js | Visualisasi data |

## 🗄️ Arsitektur Basis Data

Proyek ini menggunakan pendekatan basis data hibrida dengan menggabungkan dua jenis basis data:

- **MongoDB:** Digunakan untuk menyimpan data berbasis dokumen sesuai kebutuhan pengolahan sistem.
- **Supabase:** Digunakan sebagai basis data relasional untuk menyimpan dan mengelola data terstruktur.

Kedua basis data diintegrasikan melalui proses ETL sehingga data dapat diproses dan dimanfaatkan untuk kebutuhan analisis persediaan.

## 🔄 Alur Kerja Sistem

1. Dataset persediaan diperoleh dalam format CSV.
2. Python dan Pandas membaca dataset.
3. Data dibersihkan dan ditransformasikan melalui proses ETL.
4. Data hasil pengolahan dimuat ke basis data MongoDB dan Supabase sesuai pembagian fungsinya.
5. Aplikasi mengambil data yang diperlukan.
6. Dashboard menampilkan informasi dalam bentuk tabel, indikator, dan grafik.

## 📂 Struktur Proyek

```text
Hybrid-Database-Retail-Inventory/
│
├── dataset/
│   └── data.csv
│
├── etl/
│   └── etl.py
│
├── web_dashboard/
│   ├── server.py
│   ├── templates/
│   └── static/
│
├── scheduler.py
├── requirements.txt
├── test_connection.py
└── README.md
```

*Catatan: Struktur di atas merupakan contoh susunan. Sesuaikan nama folder dan file dengan struktur proyek yang benar.*

## ⚙️ Instalasi dan Menjalankan Proyek

### 1. Clone Repository

```bash
git clone https://github.com/USERNAME/Hybrid-Database-Retail-Inventory.git
```

### 2. Masuk ke Folder Proyek

```bash
cd Hybrid-Database-Retail-Inventory
```

### 3. Buat Virtual Environment

```bash
python -m venv .venv
```

### 4. Aktifkan Virtual Environment

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### 5. Instalasi Library

```bash
pip install -r requirements.txt
```

### 6. Konfigurasi Database

Atur informasi koneksi MongoDB dan Supabase sesuai konfigurasi database yang digunakan. Simpan kredensial secara aman dan jangan mengunggah file yang berisi password atau API key ke repository publik.

### 7. Jalankan Aplikasi

Jalankan perintah sesuai file utama aplikasi yang tersedia pada repository. Jika aplikasi menggunakan Flask dengan file `server.py`, perintahnya dapat berupa:

```bash
python -m web_dashboard.server
```

Kemudian buka aplikasi melalui browser pada alamat lokal yang ditampilkan oleh Flask.

## 📊 Sumber Data

Sistem menggunakan dataset dalam format CSV sebagai sumber data utama untuk proses pengolahan dan analisis persediaan. Data tersebut diproses melalui tahapan ETL sebelum digunakan oleh aplikasi.

Karena menggunakan dataset yang tersedia, sistem berfokus pada pengolahan dan analisis data berdasarkan data yang telah dimuat, bukan transaksi stok secara langsung.
