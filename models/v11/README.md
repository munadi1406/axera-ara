# AXERA V11 — riset seleksi sinyal, 29 Desember 2026 WITA

Keputusan sementara tetap memakai V10 sebagai pembanding. Filter skor sendiri layak diuji di periode baru. Jangan promosikan V11 atau menjadikan skor sebagai peluang live. Semua simulasi offline. Validasi V3/V4 terpisah dan tidak diubah.

## Menjalankan ulang

Python 3.12. Kerjakan di salinan karena hasil lokal ditulis ulang.

```
python -m pip install -r requirements.txt
python daily.py
python diagnostics.py
python -m unittest -v test_v11
```

## Harian

Input Top 10 V10 dan ringkasan harian dari arsip yang sama. V10 mengurutkan ulang sepuluh nama V4. Model belajar dari Top 10 dengan label yang lolos audit. Label memakai proksi batas ARA V9 dari dua cara pembulatan. Acuan tidak cocok, data tidak sah dan pembulatan ambigu tetap dalam penyebut evaluasi tanpa kredit. Snapshot papan Desember 2026 untuk data lama berpotensi bias. Skor hanya dibentuk dengan data hingga penutupan sebelum target.

Setelah 20 sesi pertama, setiap hari regresi logistik berpenalti L2 (C 0,05) dilatih ulang pada seluruh sesi sebelumnya. Median dan standardisasi dipelajari hanya dari data latih. Fitur mencakup skor komponen, konsensus peringkat, breadth dan deviasi terhadap lima sesi sebelumnya, likuiditas, perubahan nilai transaksi dan posisi harga. Sinyal dianggap lemah jika high melampaui maksimum 20 observasi terdahulu namun penutupan kembali di bawah atau sama dengan maksimum, atau jika ekor atas melebihi 4% harga sebelumnya dan penutupan berada di separuh bawah rentang. Riwayat kurang dari 10 observasi juga ditahan. Ini pola kegagalan yang sudah terlihat sebelum sesi target. Tidak mengidentifikasi niat pelaku pasar.

V11 menyaring tiga pilihan awal tanpa pengganti. Skor minimum 0,15. Tolak THIN, frekuensi kurang dari 100, nilai di bawah Rp50 juta, atau penutupan lemah. Batas riset heuristik. Skor belum dikalibrasi. Kolom signal, liquidity dan close_filter menguji masing-masing syarat secara terpisah. Kolom missed menghitung hit V10 yang dibuang, bukan seluruh kejadian di bursa. Pada 40 sesi evaluasi utama, V10 20/120, filter skor 17/84, V11 9/48. Presisi bersyarat dan cakupan harus dibaca bersama. Interval selisih presisi berpasangan memakai 5.000 bootstrap blok melingkar lima hari. Semua interval memuat nol. Tiga tanggal 22, 23 dan 28 Desember hanya rekonstruksi tambahan. V11 0/1. Semua periode pernah dieksplorasi.

## Intraday terpisah

diagnostics.py mengambil 21.500 baris prediksi historis V8, mengulangi pemilihan V5 untuk simulasi ekonomi pada 10.10, 10.20 dan 10.35 WITA selama 20 sesi. Kolom checkpoint menyatakan menit sejak tengah malam. Filter nilai transaksi kumulatif minimal Rp50 juta, proksi biaya maksimal 2%, penurunan dari puncak maksimal 2% dan posisi penutupan minimal 60% rentang. Ini uji aturan intraday berbeda dari model harian. Ticker dapat berulang. Tidak ada bukti eksekusi aktual. Asumsi V8 dalam README_V8.md, termasuk satu lot, jeda 10 menit ditambah slot berikutnya, fee 0,15% dan 0,25%, slippage satu tick, target 3%, stop 2%, kedaluwarsa 30 menit. No fill dihitung nol dan hasil tak terverifikasi diberi penalti asumsi 3%. Rata-rata per pilihan dalam pecahan, bukan imbal hasil portofolio. Pada penalti ini hasil −0,885% menjadi −0,836%. Jika kasus tak diketahui diasumsikan nol, hasil −0,718% menjadi −0,793%. Kesimpulan sensitif terhadap penalti.

## Data transaksi

flow.py menerima JSON dengan as_of berzona waktu, authorized, calendar_verified, complete_window dan aggressor_verified yang harus benar berdasarkan verifikasi eksternal. books perlu dua atau lebih snapshot lima level. trades harus memuat id unik, ticker, source, exchange_time, received_at, shares dan aggressor BUY atau SELL resmi. Lihat contoh sintetis test_v11.py. Untuk pemakaian offline jalankan python flow.py berkas.json. Modul mempercayai verifikasi eksternal, memeriksa keselarasan waktu, menghitung ketimpangan volume transaksi dan kedalaman secara terpisah. Tidak ada data transaksi berlabel atau order book aktual, model arus transaksi terlatih, koneksi broker maupun order.

## Keluaran

results/decisions.csv memuat keputusan dan alasan, results/Axera-V11-Backtest.csv merangkum presisi dan cakupan, results/bootstrap.csv berisi interval 95%, results/intraday.csv dan intraday_picks.csv mendokumentasikan simulasi intraday. MANIFEST.json mencatat SHA256 berkas paket.
