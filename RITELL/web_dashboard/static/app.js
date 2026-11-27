
'use strict';

const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];

const paths = {
    home: 'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    box: 'M3 7l9-5 9 5v10l-9 5-9-5z M3 7l9 5 9-5 M12 12v10 M7.5 4.5l9 5',
    sales: 'M3 3v18h18 M7 15l4-5 4 3 5-7',
    restock: 'M4 12h16 M12 4v16 M5 5h14v14H5z',
    database: 'M3 6a9 3 0 1 0 18 0 9 3 0 1 0-18 0 M3 6v12a9 3 0 0 0 18 0V6 M3 12a9 3 0 0 0 18 0',
    help: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M9 9a3 3 0 0 1 6 0c0 2-3 2-3 4 M12 17h.01',
    refresh: 'M20 7a9 9 0 0 0-15-1L3 9 M3 3v6h6 M4 17a9 9 0 0 0 15 1l2-3 M21 21v-6h-6',
    filter: 'M3 6h18 M7 12h10 M10 18h4 M7 3v6 M16 9v6',
    menu: 'M3 6h18 M3 12h18 M3 18h18',
    close: 'M6 6l12 12 M18 6 6 18',
    arrow: 'M4 12h16 M14 6l6 6-6 6',
    calendar: 'M3 5h18v16H3z M7 2v6 M17 2v6 M3 10h18',
    clock: 'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 6v6l4 2',
    alert: 'M12 3l10 18H2z M12 9v5 M12 17h.01',
    download: 'M12 3v12 M7 10l5 5 5-5 M4 17v4h16v-4',
    check: 'M4 12l5 5L20 6',
    search: 'M11 18a7 7 0 1 0 0-14 7 7 0 0 0 0 14 M16 16l5 5'
};

const icon = n => `
    <svg viewBox="0 0 24 24"
         fill="none"
         stroke="currentColor"
         stroke-width="1.65"
         stroke-linecap="round"
         stroke-linejoin="round"
         aria-hidden="true">
        <path d="${paths[n] || paths.box}"/>
    </svg>
`;

$$('[data-icon]').forEach(e => {
    e.innerHTML = icon(e.dataset.icon);
});

const pages = [
    ['ringkasan', 'Ringkasan', 'home'],
    ['persediaan', 'Persediaan', 'box'],
    ['penjualan', 'Penjualan', 'sales'],
    ['restock', 'Saran Tambah Stok', 'restock'],
    ['kualitas', 'Kualitas Data & ETL', 'database']
];

$('#nav').innerHTML = pages.map(([id, label, ic]) => `
    <a class="nav-item" href="#${id}" data-nav="${id}">
        ${icon(ic)}${label}
    </a>
`).join('');

const state = {
    page: 'ringkasan',
    data: null,
    filters: {
        stores: [],
        categories: [],
        threshold: 30
    },
    busy: false,
    error: null,
    overview: false,
    overviewView: 'sales',
    last: null,
    restockOnly: true
};

const number = new Intl.NumberFormat('id-ID', {
    maximumFractionDigits: 2
});

const fmt = x =>
    x == null || x === ''
        ? '—'
        : typeof x === 'number'
            ? number.format(x)
            : String(x);

const esc = x => String(x ?? '—').replace(
    /[&<>"']/g,
    c => ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;'
    }[c])
);

const date = x => x
    ? new Intl.DateTimeFormat('id-ID', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
        timeZone: 'UTC'
    }).format(new Date(x))
    : '—';

const stamp = x => x
    ? new Intl.DateTimeFormat('id-ID', {
        dateStyle: 'medium',
        timeStyle: 'short',
        timeZone: 'Asia/Jakarta'
    }).format(new Date(x)) + ' WIB'
    : '—';

const status = x => ({
    RECOMMENDED: 'Perlu tambah stok',
    NORMAL: 'Stok cukup',
    SUCCESS: 'Berhasil',
    FAILED: 'Gagal',
    RUNNING: 'Sedang berjalan'
}[x] || x || 'Belum tersedia');

const urgencyColors = {
    'Kritis': '#ef7777',
    'Rendah': '#ffd18a',
    'Perlu perhatian': '#84b7f8',
    'Cukup': '#81e5bd',
    'Belum dapat dinilai': '#a2b8b6'
};

const urgencyHelp =
    'Kritis: kurang dari 1 hari · ' +
    'Rendah: 1–3 hari · ' +
    'Perlu perhatian: lebih dari 3 hingga kurang dari 9 hari · ' +
    'Cukup: minimal 9 hari. ' +
    'Belum dapat dinilai jika data tidak valid atau rata-rata penjualan tidak positif. ' +
    'Batas ini adalah acuan tampilan, bukan perubahan rumus ETL.';

const cat = x => state.data?.meta.categoryLabels[x] || x;

const reg = x => ({
    North: 'Utara',
    South: 'Selatan',
    East: 'Timur',
    West: 'Barat'
}[x] || x);


// ==================================================
// ILUSTRASI HERO
// ==================================================

const art = `
<svg viewBox="0 0 360 245" fill="none" aria-hidden="true">
    <defs>
        <linearGradient id="boxfront" x1="0" y1="0" x2="1" y2="1">
            <stop stop-color="#74c9ac"/>
            <stop offset="1" stop-color="#377a6e"/>
        </linearGradient>
        <linearGradient id="boxtop">
            <stop stop-color="#b9f4db"/>
            <stop offset="1" stop-color="#73d5b4"/>
        </linearGradient>
    </defs>

    <ellipse cx="182" cy="130" rx="153" ry="91"
        transform="rotate(-10 182 130)"
        stroke="#80d4bb" opacity=".25" class="orbit"/>

    <ellipse cx="182" cy="201" rx="105" ry="15"
        fill="#091d1c" opacity=".45"/>

    <g class="float">
        <path d="M106 100l80-45 77 44-78 48z"
            fill="url(#boxtop)"/>
        <path d="M106 100v68l79 43v-64z"
            fill="url(#boxfront)"/>
        <path d="M185 147l78-48v69l-78 43z"
            fill="#2d655e"/>
        <path d="M139 81l78 44v25l-18 10v-25l-78-44z"
            fill="#e4f8d6" opacity=".65"/>
        <path d="M123 152l26 14m-26-5 17 9"
            stroke="#c8f5e1" stroke-width="3"
            stroke-linecap="round"/>
    </g>

    <g class="float slow">
        <rect x="10" y="44" width="106" height="69" rx="13"
            fill="#193533" stroke="#6bb49d"/>
        <path d="M26 93h70M30 86l18-14 13 7 16-20 16 5"
            stroke="#85e4ba" stroke-width="3"
            stroke-linecap="round" stroke-linejoin="round"/>
        <circle cx="93" cy="64" r="4" fill="#d1fae4"/>
    </g>

    <g class="float slow">
        <rect x="252" y="18" width="86" height="65" rx="13"
            fill="#193533" stroke="#6bb49d"/>
        <path d="M270 65V48m15 17V38m15 27V52m15 13V30"
            stroke="#8bdcba" stroke-width="9"
            stroke-linecap="round"/>
    </g>

    <g class="float">
        <circle cx="292" cy="180" r="27"
            fill="#244c43" stroke="#81e5bd"/>
        <path d="M279 180l8 8 17-18"
            stroke="#aaf2d2" stroke-width="4"
            stroke-linecap="round" stroke-linejoin="round"/>
    </g>

    <circle cx="64" cy="166" r="5" fill="#ffd18a"/>
    <circle cx="234" cy="37" r="4" fill="#aaf2d2"/>
</svg>
`;


// ==================================================
// KOMPONEN ANTARMUKA
// ==================================================

function heading(title, desc, extra = '') {
    return `
        <div class="page-heading">
            <div>
                <div class="eyebrow">ANALITIK RITEL</div>
                <h1>${title}</h1>
                <p>${desc}</p>
            </div>
            ${extra}
        </div>
    `;
}

function hero() {
    return `
        <div class="intro">
            <div>
                <div class="eyebrow">
                    RUANG KERJA PERSEDIAAN
                </div>

                <h1>
                    Pahami stok.<br>
                    Ambil keputusan<br>
                    lebih tepat.
                </h1>

                <p>
                    Ketahui barang yang tersedia, apa yang paling
                    banyak terjual, dan produk mana yang perlu
                    ditambah. Semua dalam satu dashboard.
                </p>

                <div class="intro-actions">
                    <button class="btn primary" data-action="explore">
                        Jelajahi data ${icon('arrow')}
                    </button>

                    <button class="btn outline" data-action="about">
                        Cara membaca dashboard
                    </button>
                </div>
            </div>

            <div class="hero-art">${art}</div>
        </div>
    `;
}

function metric(label, value, note, ic = 'box', tone = '') {
    return `
        <article class="metric">
            <div class="metric-top">
                <span class="tile-icon ${tone}">
                    ${icon(ic)}
                </span>
                ${label}
            </div>

            <div class="metric-value"
                ${typeof value === 'number'
                    ? `data-value="${value}"`
                    : ''}>
                ${esc(fmt(value))}
            </div>

            <small>${note}</small>
        </article>
    `;
}

function section(title, desc = '', extra = '') {
    return `
        <div class="section-head">
            <div>
                <h2>${title}</h2>
                ${desc ? `<p>${desc}</p>` : ''}
            </div>
            ${extra}
        </div>
    `;
}

function card(title, description, id, ic, tone = '') {
    return `
        <button class="route-card" data-go="${id}">
            <div class="row-between">
                <span class="tile-icon ${tone}">
                    ${icon(ic)}
                </span>
                <span class="arrow">${icon('arrow')}</span>
            </div>
            <h3>${title}</h3>
            <p>${description}</p>
        </button>
    `;
}

function plot(id, title, description = '', tall = false) {
    return `
        <article class="panel">
            <h3>${title}</h3>
            <p class="chart-note">${description}</p>

            <div
                class="chart ${tall ? 'tall' : ''}"
                id="${id}"
                role="img"
                aria-label="${esc(title)}">
            </div>

            <details class="disclosure chart-fallback"
                     id="${id}-alt">
                <summary>Lihat data grafik</summary>
                <div></div>
            </details>
        </article>
    `;
}

function skeleton() {
    return `
        <div class="loading" aria-busy="true">
            <p class="muted">
                Mengambil data dari sumber yang dipilih…
            </p>

            <div class="grid three">
                <div class="skeleton"></div>
                <div class="skeleton"></div>
                <div class="skeleton"></div>
            </div>

            <div class="skeleton big"></div>
        </div>
    `;
}

function contextLine() {
    const m = state.data.meta;

    return `
        <div class="meta-line">
            <span>
                ${icon('calendar')}
                Penjualan: ${date(m.start)} – ${date(m.end)}
            </span>
            <span>
                ${icon('clock')}
                Catatan stok: ${date(m.snapshot)}
            </span>
            <span>
                ${icon('filter')}
                ${m.selectedStores.length} toko ·
                ${m.selectedCategories.length} kategori
            </span>
        </div>
    `;
}


// ==================================================
// HALAMAN RINGKASAN
// ==================================================

function summary() {
    const d = state.data;
    const s = d?.summary;

    let h = hero();

    if (!d) {
        return h +
            section(
                'Kenali ruang kerja',
                'Pilih analisis yang ingin dipelajari.'
            ) +
            routeCards() +
            (state.busy
                ? skeleton()
                : `
                    <div class="panel space">
                        <p class="muted">
                            Data belum tersedia. Kamu tetap dapat
                            membaca panduan dashboard.
                        </p>
                        <button class="btn outline space"
                                data-action="retry">
                            Coba lagi
                        </button>
                    </div>
                `);
    }

    h += contextLine();

    h += section(
        'Sekilas kondisi persediaan',
        'Tiga angka utama untuk memahami kondisi data yang dipilih.'
    );

    h += `
        <div class="grid three">
            ${metric(
                'Total stok',
                s.stockAvailable ? s.stock : '—',
                'Jumlah unit pada catatan terbaru',
                'box'
            )}

            ${metric(
                'Barang terjual',
                s.sold,
                'Total unit pada periode terpilih',
                'sales',
                'blue'
            )}

            ${metric(
                'Perlu tambah stok',
                s.restockAvailable ? s.recommended : '—',
                'Kombinasi toko dan produk',
                'alert',
                'amber'
            )}
        </div>
    `;

    let msg = !s.restockAvailable
        ? 'Belum ada data rekomendasi untuk filter ini.'
        : s.recommended > 0
            ? `
                <strong>
                    ${fmt(s.recommended)} kombinasi toko–produk
                </strong>
                diperkirakan membutuhkan tambahan stok.
                Periksa daftar prioritas untuk mengetahui
                jumlah yang disarankan.
            `
            : 'Tidak ada kombinasi toko–produk yang ditandai perlu ditambah pada filter ini.';

    h += `
        <div class="insight">
            <span class="tile-icon amber">
                ${icon('alert')}
            </span>

            <div>
                <h3>Yang perlu diperhatikan</h3>
                <p>${msg}</p>
            </div>

            <button class="btn small outline" data-go="restock">
                Lihat saran ${icon('arrow')}
            </button>
        </div>
    `;

    h += section(
        'Apa yang ingin kamu ketahui?',
        'Buka analisis yang sesuai dengan kebutuhanmu.'
    );

    h += routeCards();

    h += `
        <details id="overview"
                 class="disclosure overview-data"
                 ${state.overview ? 'open' : ''}>
            <summary>
                Jelajahi grafik dan ringkasan lengkap
            </summary>

            <div id="overview-content">
                ${state.overview ? overviewContent() : ''}
            </div>
        </details>
    `;

    return h;
}

function routeCards() {
    return `
        <div class="grid three">
            ${card(
                'Berapa stok yang tersedia?',
                'Bandingkan stok per toko, kategori, dan produk.',
                'persediaan',
                'box'
            )}

            ${card(
                'Apa yang paling laris?',
                'Lihat tren, produk terlaris, dan perkiraan permintaan.',
                'penjualan',
                'sales',
                'blue'
            )}

            ${card(
                'Barang apa yang perlu ditambah?',
                'Lihat jumlah tambahan dan perkiraan lama stok bertahan.',
                'restock',
                'restock',
                'amber'
            )}
        </div>
    `;
}

function overviewContent() {
    const s = state.data.summary;

    return `
        <div class="grid three">
            ${metric(
                'Produk unik',
                s.products,
                'Jenis produk pada catatan stok',
                'box'
            )}

            ${metric(
                'Toko terpantau',
                s.stores,
                'Toko pada catatan stok',
                'home'
            )}

            ${metric(
                'Produk stok berlebih',
                s.overstock,
                `Perkiraan stok > ${state.data.meta.threshold} hari`,
                'alert',
                'amber'
            )}
        </div>

        ${section(
            'Pilih sudut pandang',
            'Grafik interaktif: arahkan kursor atau buka data grafik.'
        )}

        <div class="segment" aria-label="Jenis analisis">
            ${[
                ['sales', 'Tren penjualan'],
                ['stock', 'Distribusi stok'],
                ['restock', 'Kondisi stok']
            ].map(([k, l]) => `
                <button
                    data-overview="${k}"
                    aria-pressed="${state.overviewView === k}">
                    ${l}
                </button>
            `).join('')}
        </div>

        <div id="overview-chart" class="space">
            ${overviewPlot()}
        </div>

        ${section(
            'Prioritas penambahan stok',
            '10 kombinasi dengan jumlah tambahan tertinggi.'
        )}

        <div class="panel" id="priorities"></div>

        <div class="disclosure">
            <div class="row-between">
                <div>
                    <h3>Informasi database</h3>

                    <p>
                        Supabase: ${fmt(state.data.quality.rows)} baris ·
                        MongoDB:
                        ${fmt(state.data.quality.collections.inventory_logs)}
                        catatan stok ·
                        ETL: ${esc(status(state.data.quality.etl.status))}
                    </p>
                </div>

                <button class="btn small outline" data-go="kualitas">
                    Lihat detail ${icon('arrow')}
                </button>
            </div>
        </div>
    `;
}

function overviewPlot() {
    if (state.overviewView === 'stock') {
        return `
            <div class="grid two">
                ${plot(
                    'ov-cat',
                    'Stok per kategori',
                    'Unit pada catatan stok terbaru.'
                )}

                ${plot(
                    'ov-store',
                    'Stok per toko',
                    'Bandingkan jumlah antar toko.'
                )}
            </div>
        `;
    }

    if (state.overviewView === 'restock') {
        return plot(
            'ov-restock',
            'Tingkat urgensi persediaan',
            'Perkiraan berapa lama stok bertahan per kombinasi toko–produk.'
        ) + `
            <p class="chart-note space">
                ${urgencyHelp}
            </p>
        `;
    }

    return plot(
        'ov-sales',
        'Perkembangan penjualan',
        'Unit terjual selama periode pilihan.',
        true
    );
}


// ==================================================
// HALAMAN PERSEDIAAN
// ==================================================

function inventory() {
    const s = state.data.summary;

    return heading(
        'Persediaan',
        'Kenali ketersediaan barang dari catatan terakhir setiap toko dan produk.'
    ) + contextLine() + `
        <div class="grid three">
            ${metric(
                'Total stok',
                s.stockAvailable ? s.stock : '—',
                'Unit pada snapshot terbaru'
            )}

            ${metric(
                'Produk unik',
                s.products,
                'Jenis produk'
            )}

            ${metric(
                'Toko terpantau',
                s.stores,
                'Toko pada snapshot',
                'home'
            )}
        </div>

        ${section('Di mana stok tersimpan?')}

        <div class="grid two">
            ${plot(
                'inv-category',
                'Stok menurut kategori',
                'Total unit menurut kategori produk.'
            )}

            ${plot(
                'inv-store',
                'Stok menurut toko',
                'Total unit menurut kode toko.'
            )}
        </div>

        ${section('Produk dengan stok tertinggi dan terendah')}

        <div class="grid two">
            ${plot(
                'inv-high',
                '10 produk dengan stok tertinggi',
                'Jumlah stok lintas toko yang dipilih.'
            )}

            ${plot(
                'inv-low',
                '10 produk dengan stok terendah',
                'Jumlah stok lintas toko yang dipilih.'
            )}
        </div>

        ${section(
            'Rincian persediaan',
            'Cari, urutkan, atau unduh semua baris yang cocok.'
        )}

        <div class="panel" id="inventory-table"></div>

        <details class="disclosure">
            <summary>Tentang catatan aktivitas stok</summary>
            <p>
                MongoDB stock_movements:
                ${fmt(state.data.quality.collections.stock_movements)}
                dokumen. Catatan ini adalah ringkasan aktivitas
                turunan dataset Kaggle, bukan transaksi masuk
                dan keluar gudang aktual.
            </p>
        </details>
    `;
}


// ==================================================
// HALAMAN PENJUALAN
// ==================================================

function sales() {
    const s = state.data.summary;

    return heading(
        'Penjualan',
        'Bandingkan performa produk dan lihat perubahan permintaan dari waktu ke waktu.'
    ) + contextLine() + `
        <div class="grid two">
            ${metric(
                'Total unit terjual',
                s.sold,
                'Akumulasi periode terpilih',
                'sales',
                'blue'
            )}

            ${metric(
                'Produk pada data penjualan',
                state.data.tables.sales.length,
                'Produk unik pada periode pilihan',
                'box'
            )}
        </div>

        ${section(
            'Bagaimana tren penjualan?',
            'Ubah tingkat detail grafik tanpa memuat ulang halaman.',
            `
                <div class="segment" aria-label="Granularitas tren">
                    <button data-period="daily" aria-pressed="true">
                        Harian
                    </button>

                    <button data-period="monthly" aria-pressed="false">
                        Bulanan
                    </button>
                </div>
            `
        )}

        ${plot(
            'sales-trend',
            'Perkembangan unit terjual',
            'Arahkan kursor pada grafik untuk melihat nilai.',
            true
        )}

        ${section('Apa yang paling banyak dan sedikit terjual?')}

        <div class="grid two">
            ${plot(
                'sales-high',
                '10 produk terlaris',
                'Total penjualan selama periode pilihan.'
            )}

            ${plot(
                'sales-low',
                '10 produk paling sedikit terjual',
                'Total penjualan selama periode pilihan.'
            )}
        </div>

        ${section('Penjualan menurut kategori')}

        <div class="grid split">
            ${plot(
                'sales-cat',
                'Distribusi penjualan',
                'Persentase unit terjual per kategori.'
            )}

            <article class="panel" id="sales-table"></article>
        </div>

        ${section(
            'Bandingkan dengan perkiraan permintaan',
            'Hanya baris dengan perkiraan yang valid yang dibandingkan.'
        )}

        ${plot(
            'sales-forecast',
            'Penjualan aktual dan perkiraan permintaan',
            'Kedua seri menggunakan observasi yang sama.',
            true
        )}
    `;
}


// ==================================================
// HALAMAN SARAN TAMBAH STOK
// ==================================================

function restock() {
    const s = state.data.summary;
    const q = state.data.quality;

    return heading(
        'Saran Tambah Stok',
        'Lihat rekomendasi jumlah barang yang sebaiknya ditambah.'
    ) + contextLine() + `
        <div class="grid three">
            ${metric(
                'Kombinasi dianalisis',
                s.restockAvailable ? s.pairs : '—',
                'Setiap pasangan toko dan produk'
            )}

            ${metric(
                'Perlu tambah stok',
                s.restockAvailable ? s.recommended : '—',
                'Berdasarkan rekomendasi ETL',
                'alert',
                'amber'
            )}

            ${metric(
                'Jumlah tambahan',
                s.restockAvailable ? s.recommendedQty : '—',
                'Total unit yang disarankan',
                'restock'
            )}
        </div>

        ${section('Tentukan prioritas penambahan')}

        <div class="grid split">
            ${plot(
                'restock-chart',
                'Tingkat urgensi persediaan',
                'Perkiraan daya tahan stok per pasangan toko–produk.'
            )}

            <article class="panel">
                <div class="eyebrow">CARA MEMBACA</div>

                <h2 class="space">
                    Saran, bukan pesanan otomatis.
                </h2>

                <p class="muted space">
                    Jumlah tambahan dihitung dari rata-rata
                    penjualan dan persediaan yang masih tersedia.
                </p>

                <p class="chart-note space">
                    ${urgencyHelp}
                </p>

                <p class="chart-note">
                    Status ETL:
                    ${fmt(s.recommended)} perlu tambah stok
                    dari ${fmt(s.pairs)} kombinasi.
                </p>

                <details class="disclosure">
                    <summary>Lihat metode perhitungan</summary>
                    <p>
                        Rumus: maks(0, pembulatan ke atas
                        (rata-rata penjualan harian ×
                        (waktu tunggu + cakupan cadangan)
                        − stok saat ini)).

                        Default proyek: 30 hari histori,
                        7 hari waktu tunggu, 2 hari cadangan;
                        parameter dapat diubah pada konfigurasi ETL.
                        Asumsi ini bukan data supplier aktual.
                    </p>
                </details>

                <p class="chart-note space">
                    Batch:
                    ${esc(q.restockBatch.run_id || 'Belum tersedia')}
                    <br>
                    Waktu:
                    ${esc(q.restockBatch.generated_at || 'Belum tersedia')}
                </p>
            </article>
        </div>

        ${section(
            'Daftar rekomendasi',
            'Pilih produk yang perlu ditambah atau lihat semua kombinasi.',
            `
                <div class="segment">
                    <button data-rest="yes"
                            aria-pressed="${state.restockOnly}">
                        Perlu ditambah
                    </button>

                    <button data-rest="all"
                            aria-pressed="${!state.restockOnly}">
                        Semua
                    </button>
                </div>
            `
        )}

        <div class="panel" id="restock-table"></div>
    `;
}


// ==================================================
// HALAMAN KUALITAS DATA DAN ETL
// ==================================================

function quality() {
    const q = state.data.quality;

    return heading(
        'Kualitas Data & ETL',
        'Pantau kelengkapan data dan integrasi database. Informasi teknis untuk evaluasi proyek.'
    ) + `
        <div class="grid four">
            ${metric(
                'Baris fakta',
                q.rows,
                'Supabase',
                'database'
            )}

            ${metric(
                'Data duplikat',
                q.duplicate,
                'Kunci tanggal, toko, produk',
                'check'
            )}

            ${metric(
                'Perkiraan kosong',
                q.missingForecast,
                'Nilai NULL yang dipertahankan',
                'alert',
                'amber'
            )}

            ${metric(
                'Perkiraan negatif',
                q.negativeForecast,
                'Nilai negatif tersisa',
                'alert'
            )}
        </div>

        ${section(
            'Sumber data hibrida',
            'Dua penyimpanan dengan fungsi berbeda.'
        )}

        <div class="grid two">
            <article class="panel">
                <div class="row-between">
                    <h2>Supabase</h2>
                    <span class="pill">Relasional</span>
                </div>

                <p class="chart-note">
                    Histori dan tabel dimensi
                </p>

                <div id="quality-dim"></div>
            </article>

            <article class="panel">
                <div class="row-between">
                    <h2>MongoDB</h2>
                    <span class="pill">Dokumen</span>
                </div>

                <p class="chart-note">
                    Snapshot, rekomendasi, dan log
                </p>

                <div id="quality-mongo"></div>
            </article>
        </div>

        ${section('Proses ETL terakhir')}

        <article class="panel">
            <div class="row-between">
                <h2>Status proses</h2>

                <span class="pill ${
                    q.etl.status === 'FAILED'
                        ? 'red'
                        : q.etl.status === 'RUNNING'
                            ? 'amber'
                            : ''
                }">
                    ${esc(status(q.etl.status))}
                </span>
            </div>

            <dl class="kv">
                ${Object.entries({
                    batch_id: 'ID batch',
                    source_file: 'File sumber',
                    started_at: 'Mulai',
                    finished_at: 'Selesai',
                    duration_seconds: 'Durasi (detik)',
                    records_read: 'Baris dibaca',
                    records_loaded: 'Baris dimuat',
                    records_rejected: 'Baris ditolak'
                }).map(([k, v]) => `
                    <dt>${v}</dt>
                    <dd>${esc(fmt(q.etl[k]))}</dd>
                `).join('')}
            </dl>

            ${q.etlError
                ? `
                    <p class="error">
                        ETL terakhir mencatat kesalahan.
                        Periksa log lokal ETL; detail sensitif
                        tidak ditampilkan.
                    </p>
                `
                : ''}
        </article>

        <details class="disclosure">
            <summary>Ringkasan analitik dari MongoDB</summary>

            <div id="quality-analytics"></div>

            <p>
                ${esc(q.analyticsNotes || 'Belum ada catatan analitik.')}
            </p>
        </details>

        <details class="disclosure">
            <summary>Catatan validasi dan sumber data</summary>

            <p>
                Tanggal tidak valid: ${fmt(q.missingDate)}.
                Jumlah target tabel diambil dari dataset awal
                73.100 baris; ini bukan batas pertumbuhan data.
                Data bersumber dari CSV historis, bukan transaksi
                ritel langsung. Cache pembacaan database
                berlaku 5 menit.
            </p>
        </details>
    `;
}


// ==================================================
// KONFIGURASI KOLOM TABEL
// ==================================================

const tableColumns = {
    inventory: [
        ['date', 'Tanggal'],
        ['store_id', 'Toko'],
        ['product_id', 'Produk'],
        ['category', 'Kategori'],
        ['region', 'Wilayah'],
        ['inventory_level', 'Stok (unit)'],
        ['units_sold', 'Terjual'],
        ['units_ordered', 'Dipesan']
    ],

    sales: [
        ['product_id', 'Produk'],
        ['units_sold', 'Total terjual'],
        ['average_daily_sales', 'Rata-rata per observasi'],
        ['observation_days', 'Hari observasi']
    ],

    restock: [
        ['store_id', 'Toko'],
        ['product_id', 'Produk'],
        ['category', 'Kategori'],
        ['current_stock', 'Stok saat ini'],
        ['average_daily_sales', 'Rata-rata harian'],
        ['stock_cover_days', 'Stok bertahan (hari)'],
        ['urgency', 'Urgensi'],
        ['recommended_quantity', 'Saran tambahan'],
        ['status', 'Status'],
        ['calculation_method', 'Metode ETL']
    ],

    priorities: [
        ['store_id', 'Toko'],
        ['product_id', 'Produk'],
        ['current_stock', 'Stok saat ini'],
        ['average_daily_sales', 'Rata-rata harian'],
        ['stock_cover_days', 'Stok bertahan (hari)'],
        ['urgency', 'Urgensi'],
        ['recommended_quantity', 'Saran tambahan'],
        ['status', 'Status']
    ]
};

function labelCell(k, v) {
    return k === 'category' ? cat(v)
        : k === 'region' ? reg(v)
        : k === 'status' ? status(v)
        : k === 'date' ? date(v)
        : fmt(v);
}

function cell(k, v) {
    if (k === 'urgency') {
        return `
            <span class="pill"
                  style="color:${urgencyColors[v] || '#a2b8b6'};
                         border-color:currentColor;
                         background:transparent">
                ${esc(fmt(v))}
            </span>
        `;
    }

    if (k === 'status') {
        return `
            <span class="pill ${
                ['RECOMMENDED', 'Perlu cek', 'RUNNING'].includes(v)
                    ? 'amber'
                    : v === 'FAILED'
                        ? 'red'
                        : ''
            }">
                ${esc(labelCell(k, v))}
            </span>
        `;
    }

    return esc(labelCell(k, v));
}


// ==================================================
// TABEL INTERAKTIF DAN EKSPOR CSV
// ==================================================

function table(
    id,
    rows,
    cols,
    {
        download = false,
        search = true,
        title = 'Rincian data',
        filename = id + '.csv',
        size = 10
    } = {}
) {
    const root = document.getElementById(id);

    if (!root) return;

    let query = '';
    let page = 0;
    let sort = null;
    let asc = true;

    root.innerHTML = `
        <div class="table-top">
            <h3>${esc(title)}</h3>

            <div class="table-actions">
                ${search
                    ? `
                        <input type="search"
                               aria-label="Cari ${esc(title)}"
                               placeholder="Cari data…">
                    `
                    : ''}

                ${download
                    ? `
                        <button class="btn small outline" data-export>
                            ${icon('download')} CSV
                        </button>
                    `
                    : ''}
            </div>
        </div>

        <div class="table-scroll"
             tabindex="0"
             aria-label="Tabel ${esc(title)}">

            <table>
                <thead>
                    <tr>
                        ${cols.map(([key, label]) => `
                            <th scope="col" data-th="${key}">
                                <button data-sort="${key}">
                                    ${esc(label)}
                                    <span aria-hidden="true">↕</span>
                                </button>
                            </th>
                        `).join('')}
                    </tr>
                </thead>

                <tbody></tbody>
            </table>
        </div>

        <div class="pager">
            <span data-info></span>

            <div class="table-actions">
                <button class="btn small outline"
                        data-prev
                        aria-label="Halaman sebelumnya">
                    ‹
                </button>

                <button class="btn small outline"
                        data-next
                        aria-label="Halaman berikutnya">
                    ›
                </button>
            </div>
        </div>
    `;

    function matched() {
        let v = rows.filter(r =>
            !query ||
            cols.some(([k]) =>
                String(labelCell(k, r[k]))
                    .toLowerCase()
                    .includes(query)
            )
        );

        if (sort) {
            v.sort((a, b) => {
                const x = a[sort];
                const y = b[sort];

                return (
                    typeof x === 'number' &&
                    typeof y === 'number'
                        ? x - y
                        : String(x ?? '').localeCompare(
                            String(y ?? ''),
                            'id',
                            { numeric: true }
                        )
                ) * (asc ? 1 : -1);
            });
        }

        return v;
    }

    function renderTable() {
        const items = matched();

        const max = Math.max(
            0,
            Math.ceil(items.length / size) - 1
        );

        page = Math.min(page, max);

        const slice = items.slice(
            page * size,
            (page + 1) * size
        );

        root.querySelector('tbody').innerHTML = slice.length
            ? slice.map(r => `
                <tr>
                    ${cols.map(([k]) => `
                        <td>${cell(k, r[k])}</td>
                    `).join('')}
                </tr>
            `).join('')
            : `
                <tr>
                    <td colspan="${cols.length}" class="empty">
                        Tidak ada data yang cocok.
                    </td>
                </tr>
            `;

        root.querySelector('[data-info]').textContent =
            items.length
                ? `${page * size + 1}–${Math.min(
                    (page + 1) * size,
                    items.length
                )} dari ${items.length} baris`
                : '0 baris';

        root.querySelector('[data-prev]').disabled = page === 0;
        root.querySelector('[data-next]').disabled = page >= max;

        root.querySelectorAll('[data-th]').forEach(th => {
            th.setAttribute(
                'aria-sort',
                th.dataset.th === sort
                    ? asc ? 'ascending' : 'descending'
                    : 'none'
            );

            th.querySelector('span').textContent =
                th.dataset.th === sort
                    ? asc ? '↑' : '↓'
                    : '↕';
        });
    }

    root.querySelector('input')?.addEventListener('input', e => {
        query = e.target.value.trim().toLowerCase();
        page = 0;
        renderTable();
    });

    root.querySelector('[data-prev]').onclick = () => {
        page--;
        renderTable();
    };

    root.querySelector('[data-next]').onclick = () => {
        page++;
        renderTable();
    };

    root.querySelectorAll('[data-sort]').forEach(b => {
        b.onclick = () => {
            if (sort === b.dataset.sort) {
                asc = !asc;
            } else {
                sort = b.dataset.sort;
                asc = true;
            }

            page = 0;
            renderTable();
        };
    });

    root.querySelector('[data-export]')
        ?.addEventListener('click', () => {

            const quote = x => {
                let s = String(x ?? '');

                if (
                    typeof x === 'string' &&
                    /^[=+\-@\t\r]/.test(s)
                ) {
                    s = "'" + s;
                }

                return '"' + s.replaceAll('"', '""') + '"';
            };

            const csv = [
                cols.map(([k]) => quote(k)).join(','),
                ...matched().map(r =>
                    cols.map(([k]) => quote(r[k])).join(',')
                )
            ].join('\r\n');

            const url = URL.createObjectURL(
                new Blob(
                    ['\ufeff', csv],
                    { type: 'text/csv;charset=utf-8;' }
                )
            );

            const a = document.createElement('a');

            a.href = url;
            a.download = filename;
            a.click();

            setTimeout(() => URL.revokeObjectURL(url), 1000);
        });

    renderTable();
}


// ==================================================
// KONFIGURASI GRAFIK PLOTLY
// ==================================================

const chartBase = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',

    font: {
        color: '#b7ceca',
        size: 12,
        family: 'Segoe UI, sans-serif'
    },

    margin: {
        l: 55,
        r: 18,
        t: 15,
        b: 46
    },

    hoverlabel: {
        bgcolor: '#233a3b',
        font: { color: '#f0faf7' }
    },

    xaxis: {
        gridcolor: '#263b3e',
        zerolinecolor: '#334b4d',
        automargin: true
    },

    yaxis: {
        gridcolor: '#263b3e',
        zerolinecolor: '#334b4d',
        automargin: true
    },

    legend: {
        orientation: 'h',
        y: -.23
    },

    showlegend: false
};

const palette = [
    '#81e5bd',
    '#84b7f8',
    '#ffd18a',
    '#bda8f6',
    '#e697a4'
];

function draw(id, traces, options = {}, altRows = []) {
    const e = document.getElementById(id);

    if (!e) return;

    const alt = document.getElementById(id + '-alt');

    if (alt) {
        alt.querySelector('div').innerHTML = altRows.length
            ? `
                <div class="table-scroll">
                    <table>
                        <tbody>
                            ${altRows.map(r => `
                                <tr>
                                    ${r.map(v => `
                                        <td>${esc(fmt(v))}</td>
                                    `).join('')}
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            `
            : '<p>Tidak ada data grafik.</p>';
    }

    if (
        !traces.length ||
        !traces.some(t => (t.x || t.values || []).length)
    ) {
        if (window.Plotly) Plotly.purge(e);

        e.innerHTML = `
            <div class="empty">
                Tidak ada data untuk grafik ini.
            </div>
        `;

        return;
    }

    if (!window.Plotly) {
        e.innerHTML = `
            <div class="empty">
                Pustaka grafik belum tersedia.
                Buka data grafik di bawah.
            </div>
        `;

        return;
    }

    const layout = JSON.parse(
        JSON.stringify({
            ...chartBase,
            ...options
        })
    );

    Plotly.react(
        e,
        traces,
        layout,
        {
            responsive: true,
            displaylogo: false,
            displayModeBar: false,
            locale: 'id',
            scrollZoom: false
        }
    ).catch(() => {
        e.innerHTML = `
            <div class="empty">
                Grafik gagal ditampilkan.
                Buka data grafik di bawah.
            </div>
        `;
    });
}


// ==================================================
// GRAFIK BATANG
// ==================================================

function bar(id, rows, horizontal = false, categories = false) {
    const data = horizontal
        ? [...rows].reverse()
        : rows;

    const labels = data.map(r =>
        categories ? cat(r.name) : r.name
    );

    const values = data.map(r => r.value);

    draw(
        id,
        [{
            type: 'bar',

            orientation: horizontal ? 'h' : 'v',

            x: horizontal ? values : labels,
            y: horizontal ? labels : values,

            marker: {
                color: values.map((_, i) =>
                    i === values.length - 1 && horizontal
                        ? '#81e5bd'
                        : '#4bbf9a'
                ),

                line: { width: 0 }
            },

            hovertemplate:
                '%{' + (horizontal ? 'y' : 'x') + '}' +
                '<br>%{' +
                (horizontal ? 'x' : 'y') +
                ':,.0f} unit<extra></extra>'
        }],

        horizontal
            ? {
                margin: {
                    l: 100,
                    r: 18,
                    t: 10,
                    b: 40
                },

                xaxis: {
                    ...chartBase.xaxis,
                    type: 'linear',
                    rangemode: 'tozero'
                },

                yaxis: {
                    ...chartBase.yaxis,
                    type: 'category',
                    automargin: true
                }
            }
            : {
                xaxis: {
                    ...chartBase.xaxis,
                    type: 'category',
                    automargin: true
                },

                yaxis: {
                    ...chartBase.yaxis,
                    type: 'linear',
                    rangemode: 'tozero'
                }
            },

        []
    );

    const alt = document.getElementById(id + '-alt');

    if (alt) {
        alt.querySelector('div').innerHTML = rows.length
            ? `
                <div class="table-scroll">
                    <table>
                        <tbody>
                            ${rows.map(r => `
                                <tr>
                                    <td>
                                        ${esc(
                                            categories
                                                ? cat(r.name)
                                                : r.name
                                        )}
                                    </td>
                                    <td>${esc(fmt(r.value))} unit</td>
                                </tr>
                            `).join('')}
                        </tbody>
                    </table>
                </div>
            `
            : '<p>Tidak ada data.</p>';
    }
}


// ==================================================
// GRAFIK TREN PENJUALAN
// ==================================================

function line(id, rows, monthly = false) {
    if (monthly) {
        const g = {};

        for (const r of rows) {
            const k = r.date.slice(0, 7);

            g[k] = (g[k] || 0) + r.units_sold;
        }

        rows = Object.entries(g).map(([k, v]) => ({
            date: k + '-01',
            units_sold: v
        }));
    }

    draw(
        id,
        [{
            type: 'scatter',
            mode: 'lines',

            x: rows.map(r => r.date),
            y: rows.map(r => r.units_sold),

            line: {
                color: '#81e5bd',
                width: 2.5
            },

            fill: 'tozeroy',
            fillcolor: '#81e5bd18',

            hovertemplate:
                '%{x|%d %b %Y}<br>' +
                '%{y:,.0f} unit<extra></extra>'
        }],

        {
            xaxis: {
                ...chartBase.xaxis,
                type: 'date'
            },

            yaxis: {
                ...chartBase.yaxis,
                rangemode: 'tozero'
            }
        },

        rows.map(r => [
            date(r.date),
            r.units_sold
        ])
    );
}


// ==================================================
// DONUT CHART DAN URGENSI STOK
// ==================================================

function donut(id, rows, isStatus = false) {
    const allRows = rows;

    if (isStatus === 'urgency') {
        rows = rows.filter(r => r.value > 0);
    }

    const labels = rows.map(r =>
        isStatus ? status(r.name) : cat(r.name)
    );

    const values = rows.map(r => r.value);

    draw(
        id,
        [{
            type: 'pie',
            hole: .67,
            labels,
            values,
            sort: false,

            marker: {
                colors: isStatus === 'urgency'
                    ? rows.map(r =>
                        urgencyColors[r.name] || '#a2b8b6'
                    )
                    : isStatus
                        ? rows.map(r =>
                            r.name === 'RECOMMENDED'
                                ? '#ffd18a'
                                : r.name === 'NORMAL'
                                    ? '#81e5bd'
                                    : '#9ab9fb'
                        )
                        : palette,

                line: {
                    color: '#142326',
                    width: 3
                }
            },

            textinfo: 'percent',

            textfont: {
                color: '#102022',
                size: 12
            },

            hovertemplate:
                '%{label}<br>%{value:,.0f} · ' +
                '%{percent}<extra></extra>'
        }],

        {
            showlegend: true,

            margin: {
                l: 8,
                r: 8,
                t: 10,
                b: 48
            },

            legend: {
                orientation: 'h',
                x: .5,
                xanchor: 'center',
                y: -.05
            },

            annotations: values.length
                ? [{
                    text: `<b>${fmt(
                        values.reduce((a, b) => a + b, 0)
                    )}</b>`,

                    showarrow: false,

                    font: {
                        size: 22,
                        color: '#ecf7f3'
                    },

                    x: .5,
                    y: .5
                }]
                : []
        },

        allRows.map(r => [
            isStatus ? status(r.name) : cat(r.name),
            r.value
        ])
    );
}


// ==================================================
// PEMASANGAN GRAFIK DAN TABEL
// ==================================================

function drawOverview() {
    if (!state.data) return;

    const c = state.data.charts;

    if (state.overviewView === 'sales') {
        line('ov-sales', c.trend);
    } else if (state.overviewView === 'stock') {
        bar('ov-cat', c.stockCategory, true, true);
        bar('ov-store', c.stockStore);
    } else {
        donut('ov-restock', c.stockUrgency, 'urgency');
    }
}

function mountOverview() {
    if (!state.overview || !state.data) return;

    drawOverview();

    table(
        'priorities',
        state.data.tables.priorities,
        tableColumns.priorities,
        {
            title: 'Daftar prioritas',
            search: false
        }
    );
}

function mount() {
    if (!state.data) return;

    const c = state.data.charts;
    const t = state.data.tables;
    const q = state.data.quality;

    if (state.page === 'ringkasan') {
        mountOverview();
    }

    if (state.page === 'persediaan') {
        bar('inv-category', c.stockCategory, true, true);
        bar('inv-store', c.stockStore);
        bar('inv-high', c.stockHigh, true);
        bar('inv-low', c.stockLow, true);

        table(
            'inventory-table',
            t.inventory,
            tableColumns.inventory,
            {
                download: true,
                title: 'Catatan stok terbaru',
                filename: 'persediaan_terbaru.csv'
            }
        );
    }

    if (state.page === 'penjualan') {
        line(
            'sales-trend',
            c.trend,
            state.period === 'monthly'
        );

        bar('sales-high', c.salesHigh, true);
        bar('sales-low', c.salesLow, true);

        donut('sales-cat', c.salesCategory);

        table(
            'sales-table',
            t.sales,
            tableColumns.sales,
            {
                download: true,
                title: 'Ringkasan per produk',
                filename: 'ringkasan_penjualan.csv'
            }
        );

        draw(
            'sales-forecast',
            [
                {
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Penjualan aktual',

                    x: c.forecast.map(r => r.date),
                    y: c.forecast.map(r => r.actual_sales),

                    line: {
                        color: '#81e5bd',
                        width: 2
                    }
                },

                {
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Perkiraan permintaan',

                    x: c.forecast.map(r => r.date),
                    y: c.forecast.map(r => r.demand_forecast),

                    line: {
                        color: '#84b7f8',
                        width: 2,
                        dash: 'dot'
                    }
                }
            ],

            {
                showlegend: true,

                xaxis: {
                    ...chartBase.xaxis,
                    type: 'date'
                },

                margin: {
                    l: 55,
                    r: 18,
                    t: 12,
                    b: 65
                }
            },

            c.forecast.map(r => [
                date(r.date),
                r.actual_sales,
                r.demand_forecast
            ])
        );
    }

    if (state.page === 'restock') {
        donut(
            'restock-chart',
            c.stockUrgency,
            'urgency'
        );

        mountRestock();
    }

    if (state.page === 'kualitas') {
        table(
            'quality-dim',
            q.dimensions,
            [
                ['table', 'Tabel'],
                ['expected', 'Target awal'],
                ['actual', 'Aktual'],
                ['status', 'Status']
            ],
            {
                search: false,
                title: 'Validasi tabel',
                size: 10
            }
        );

        table(
            'quality-mongo',

            Object.entries(q.collections)
                .map(([name, count]) => ({
                    name,
                    count
                })),

            [
                ['name', 'Collection'],
                ['count', 'Dokumen']
            ],

            {
                search: false,
                title: 'Jumlah dokumen'
            }
        );

        table(
            'quality-analytics',

            Object.entries(q.analytics)
                .map(([name, value]) => ({
                    name,
                    value: typeof value === 'object'
                        ? JSON.stringify(value)
                        : value
                })),

            [
                ['name', 'Metrik'],
                ['value', 'Nilai']
            ],

            {
                search: false,
                title: 'Metrik batch terbaru'
            }
        );
    }
}

function mountRestock() {
    table(
        'restock-table',

        state.data.tables.restock.filter(r =>
            !state.restockOnly ||
            r.status === 'RECOMMENDED'
        ),

        tableColumns.restock,

        {
            download: true,
            title: 'Rekomendasi stok',
            filename: 'saran_tambah_stok.csv'
        }
    );
}


// ==================================================
// HEADER DAN STATUS DATABASE
// ==================================================

function updateHeader() {
    const d = state.data;

    $('#crumb-page').textContent =
        pages.find(x => x[0] === state.page)[1];

    $$('[data-nav]').forEach(a => {
        if (a.dataset.nav === state.page) {
            a.setAttribute('aria-current', 'page');
        } else {
            a.removeAttribute('aria-current');
        }
    });

    $('#refresh').disabled = state.busy;
    $('#refresh').classList.toggle('spin', state.busy);

    $('#filter-open').disabled = !d || state.busy;

    $('#source-dot').className =
        'dot ' + (state.error ? 'fail' : d ? 'ok' : '');

    $('#source-label').textContent = state.error
        ? 'Koneksi bermasalah'
        : d
            ? d.meta.demo
                ? 'Pratinjau CSV'
                : 'Database berhasil dibaca'
            : 'Menyiapkan koneksi';

    $('#source-note').textContent = d?.meta.demo
        ? 'Tidak terhubung ke database'
        : 'Supabase · MongoDB';

    $('#freshness').textContent = state.busy
        ? 'Memuat data…'
        : d
            ? 'Dimuat ' + stamp(d.meta.loadedAt)
            : 'Belum dimuat';

    const count = d
        ? Number(
            d.meta.start !== d.meta.min ||
            d.meta.end !== d.meta.max
        ) +
        Number(
            d.meta.selectedStores.length !== d.meta.stores.length
        ) +
        Number(
            d.meta.selectedCategories.length !== d.meta.categories.length
        ) +
        Number(d.meta.threshold !== 30)
        : 0;

    $('#filter-count').hidden = !count;
    $('#filter-count').textContent = count;

    $('#notice').innerHTML =
        (d?.meta.demo
            ? `
                <div class="notice">
                    Mode pratinjau CSV — menggunakan data historis
                    lokal, bukan hasil pembacaan Supabase atau MongoDB.
                    Tidak ada perubahan database.
                </div>
            `
            : '') +

        (state.error
            ? `
                <div class="error" role="alert">
                    ${esc(state.error)}

                    ${d ? ' Data terakhir tetap ditampilkan.' : ''}

                    <br>

                    <button class="btn small outline"
                            data-action="retry">
                        Coba lagi
                    </button>
                </div>
            `
            : '');
}


// ==================================================
// ANIMASI ANGKA
// ==================================================

function animateNumbers() {
    if (
        matchMedia('(prefers-reduced-motion: reduce)').matches
    ) return;

    $$('[data-value]').forEach(e => {
        const v = +e.dataset.value;

        if (!Number.isFinite(v) || !v) return;

        const start = performance.now();

        function tick(t) {
            if (!e.isConnected) return;

            const p = Math.min(
                1,
                (t - start) / 500
            );

            e.textContent = fmt(
                Math.round(
                    v * (1 - Math.pow(1 - p, 3))
                )
            );

            if (p < 1) {
                requestAnimationFrame(tick);
            } else {
                e.textContent = fmt(v);
            }
        }

        requestAnimationFrame(tick);
    });
}


// ==================================================
// RENDER HALAMAN
// ==================================================

function render(animate = false) {
    updateHeader();

    const root = $('#page');

    if (window.Plotly) {
        root.querySelectorAll('.js-plotly-plot')
            .forEach(e => Plotly.purge(e));
    }

    if (state.page === 'ringkasan') {
        root.innerHTML = summary();
    } else if (!state.data) {
        root.innerHTML = heading(
            pages.find(p => p[0] === state.page)[1],
            'Data analisis akan ditampilkan setelah sumber berhasil dibaca.'
        ) + (
            state.busy
                ? skeleton()
                : '<div class="panel empty">Data belum tersedia.</div>'
        );
    } else {
        root.innerHTML = ({
            persediaan: inventory,
            penjualan: sales,
            restock,
            kualitas: quality
        }[state.page])();
    }

    root.classList.remove('appear');

    if (animate) {
        void root.offsetWidth;

        root.classList.add('appear');

        animateNumbers();
    }

    mount();

    const overview = $('#overview');

    if (overview) {
        overview.addEventListener('toggle', () => {
            state.overview = overview.open;

            if (
                overview.open &&
                !$('#overview-content').innerHTML
            ) {
                $('#overview-content').innerHTML =
                    overviewContent();

                mountOverview();

            } else if (overview.open) {
                requestAnimationFrame(() =>
                    $$('#overview .js-plotly-plot').forEach(e => {
                        if (e.isConnected && e._fullLayout) {
                            window.Plotly?.Plots.resize(e)
                                .catch(() => {});
                        }
                    })
                );
            }
        });
    }
}


// ==================================================
// NAVIGASI
// ==================================================

function route() {
    const hash = location.hash.slice(1);

    state.page = pages.some(p => p[0] === hash)
        ? hash
        : 'ringkasan';

    state.period = 'daily';

    closeMenu();

    render(true);

    window.scrollTo({
        top: 0,
        behavior: 'instant'
    });
}

function closeMenu() {
    $('#sidebar').classList.remove('open');

    $('#menu-toggle')
        .setAttribute('aria-expanded', 'false');
}

window.addEventListener('hashchange', route);

$('#menu-toggle').onclick = () => {
    const open = $('#sidebar').classList.toggle('open');

    $('#menu-toggle')
        .setAttribute('aria-expanded', String(open));
};

document.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeMenu();
});

function openAbout() {
    if (!$('#about').open) {
        $('#about').showModal();
    }
}

$('#help-side').onclick = openAbout;
$('#about-close').onclick = () => $('#about').close();
$('#about-done').onclick = () => $('#about').close();


// ==================================================
// FILTER DATA
// ==================================================

function fillFilters(reset = false) {
    const m = state.data.meta;

    $('#start').min = $('#end').min = m.min;
    $('#start').max = $('#end').max = m.max;

    $('#start').value = reset ? m.min : m.start;
    $('#end').value = reset ? m.max : m.end;

    $('#threshold').value = reset ? 30 : m.threshold;

    $('#threshold-label').textContent =
        $('#threshold').value + ' hari';

    for (const [id, items, selected] of [
        ['stores', m.stores, m.selectedStores],

        [
            'categories',
            m.categories,
            m.selectedCategories
        ]
    ]) {
        $('#' + id).innerHTML = items.map(item => `
            <label class="choice">
                <input
                    type="checkbox"
                    value="${esc(item)}"
                    ${(reset || selected.includes(item))
                        ? 'checked'
                        : ''}>

                ${esc(
                    id === 'categories'
                        ? cat(item)
                        : item
                )}
            </label>
        `).join('');
    }
}

$('#filter-open').onclick = () => {
    if (!state.data) return;

    fillFilters();

    $('#filters').showModal();

    $('#filter-open')
        .setAttribute('aria-expanded', 'true');
};

$('#filters').addEventListener('close', () => {
    $('#filter-open')
        .setAttribute('aria-expanded', 'false');
});

$('#filter-close').onclick = () => $('#filters').close();

$('#filter-reset').onclick = () => fillFilters(true);

$('#threshold').oninput = () => {
    $('#threshold-label').textContent =
        $('#threshold').value + ' hari';
};

$('#filter-form').onsubmit = e => {
    e.preventDefault();

    if ($('#start').value > $('#end').value) {
        $('#end').setCustomValidity(
            'Tanggal akhir tidak boleh sebelum tanggal awal.'
        );

        $('#end').reportValidity();

        return;
    }

    $('#end').setCustomValidity('');

    const prior = state.filters;

    state.filters = {
        start: $('#start').value,
        end: $('#end').value,

        stores: $$('#stores input:checked')
            .map(x => x.value),

        categories: $$('#categories input:checked')
            .map(x => x.value),

        threshold: $('#threshold').value
    };

    $('#filters').close();

    load({
        filter: true,
        prior
    });
};

$('#end').oninput = $('#start').oninput = () => {
    $('#end').setCustomValidity('');
};


// ==================================================
// PEMBACAAN API BACKEND FLASK
// ==================================================

async function load({
    force = false,
    filter = false,
    prior = null,
    poll = false
} = {}) {
    if (state.busy) return;

    state.busy = true;
    state.error = null;

    if (!state.data) {
        render();
    } else {
        updateHeader();
    }

    const params = new URLSearchParams();

    for (const k of ['start', 'end', 'threshold']) {
        if (state.filters[k]) {
            params.set(k, state.filters[k]);
        }
    }

    for (const k of state.filters.stores) {
        params.append('store', k);
    }

    for (const k of state.filters.categories) {
        params.append('category', k);
    }

    if (force) {
        params.set('refresh', '1');
    }

    let changed = false;

    try {
        const res = await fetch(
            '/api/dashboard?' + params,
            { cache: 'no-store' }
        );

        const d = await res.json();

        if (!res.ok) {
            throw new Error(
                d.error || 'Tidak dapat membaca data.'
            );
        }

        changed =
            !state.data ||
            d.meta.loadedAt !== state.data.meta.loadedAt ||
            filter ||
            force;

        state.data = d;
        state.last = d.meta.loadedAt;
        state.error = null;

        if (changed) {
            render(!poll);
        }

    } catch (e) {
        state.error = e instanceof SyntaxError
            ? 'Server tidak mengirim respons yang valid.'
            : e.message || 'Tidak dapat terhubung ke server.';

        if (prior) {
            state.filters = prior;
        }

        if (!state.data) {
            render();
        }

    } finally {
        state.busy = false;

        if (!state.data) {
            render();
        } else {
            updateHeader();
        }
    }
}


// ==================================================
// INTERAKSI PENGGUNA
// ==================================================

$('#refresh').onclick = () => {
    load({ force: true });
};

document.addEventListener('click', e => {
    const b = e.target.closest('button');

    if (!b) return;

    if (b.dataset.go) {
        location.hash = b.dataset.go;
        return;
    }

    switch (b.dataset.action) {
        case 'about':
            openAbout();
            break;

        case 'retry':
            load({ force: true });
            break;

        case 'explore':
            if (!state.data) {
                document.querySelector('.loading,.panel.space')
                    ?.scrollIntoView({
                        behavior: 'smooth'
                    });

                break;
            }

            state.overview = true;

            $('#overview').open = true;

            if (!$('#overview-content').innerHTML) {
                $('#overview-content').innerHTML =
                    overviewContent();

                mountOverview();
            }

            $('#overview').scrollIntoView({
                behavior: matchMedia(
                    '(prefers-reduced-motion: reduce)'
                ).matches
                    ? 'instant'
                    : 'smooth'
            });

            break;
    }

    if (b.dataset.overview) {
        state.overviewView = b.dataset.overview;

        $$('[data-overview]').forEach(x => {
            x.setAttribute(
                'aria-pressed',
                String(x === b)
            );
        });

        $('#overview-chart')
            .querySelectorAll('.js-plotly-plot')
            .forEach(el => window.Plotly?.purge(el));

        $('#overview-chart').innerHTML = overviewPlot();

        drawOverview();
    }

    if (b.dataset.period) {
        state.period = b.dataset.period;

        $$('[data-period]').forEach(x => {
            x.setAttribute(
                'aria-pressed',
                String(x === b)
            );
        });

        line(
            'sales-trend',
            state.data.charts.trend,
            b.dataset.period === 'monthly'
        );
    }

    if (b.dataset.rest) {
        state.restockOnly = b.dataset.rest === 'yes';

        $$('[data-rest]').forEach(x => {
            x.setAttribute(
                'aria-pressed',
                String(x === b)
            );
        });

        mountRestock();
    }
});


// ==================================================
// INISIALISASI DASHBOARD DAN PEMBARUAN OTOMATIS
// ==================================================

route();
load();

setInterval(() => {
    if (
        !document.hidden &&
        !state.busy &&
        !$('#filters').open &&
        !$('#about').open
    ) {
        load({ poll: true });
    }
}, 60000);
