# AXERA V12 — riset harian, 29 Desember 2026 WITA

## Kesimpulan

Pertahankan acuan lama. V12 menyaring 45 dari 120 slot Top 3 selama 40 sesi, aktif 26 hari. Dari 45 itu ada 37 sentuhan +5% relatif penutupan sebelumnya. Sebanyak 27 sudah mencapai +5% pada pembukaan. Sebanyak 34 menyentuh −3% dan 26 menyentuh kedua sisi. Hanya 11 mencapai +5% tanpa pernah mencapai −3% pada hari itu. V10 mencatat 27/120 untuk ukuran terakhir, V11 9/48. Interval bootstrap 95% selisih V12 terhadap V10 untuk ukuran ini −10,83 sampai +11,67 poin persentase. Bukti keunggulan belum cukup. V12 menyentuh proksi ARA 10/45 dengan satu label tak pasti. Tiga sesi tambahan menghasilkan hanya satu pilihan yang menyentuh +5% sekaligus −3%, tanpa ARA.

## Risiko pembukaan

Harga pembukaan tercatat positif dan dalam rentang harian untuk 44 pilihan. Dari pembukaan, 22 mencapai +5%, 35 menyentuh −3%, 15 menyentuh keduanya. Tidak ada jaminan bisa masuk saat pembukaan. Dari 26 kasus dua sisi relatif penutupan sebelumnya, 17 sudah di sisi atas saat buka dan 2 di sisi bawah. Tujuh lainnya belum bisa diurutkan. Arsip Yahoo 5 menit V8 memiliki volume nol pada candle pemicu pertama di 25 kasus dan dua sisi dalam satu candle pada satu kasus. Informasi pembukaan memakai ringkasan harian IDX dari arsip V10. Tidak ada simulasi eksekusi, biaya, antrean atau profit.

## Metode

- Top 10 dari V10, data harian 140 ticker dari arsip V10 dan kode fitur V11. Kandidat berubah tiap hari. Pengujian historis ini mewarisi potensi bias papan historis dan survivorship. Periode sudah dipakai untuk riset sebelumnya. 20 sesi awal untuk pemanasan lalu 40 sesi utama sampai 21 Desember 2026 dan tiga sesi tambahan 22, 23 dan 28 Desember terpisah. Tidak menyentuh validasi prospektif.
- Setiap sesi, latih ulang regresi logistik berpenalti pada semua sesi sebelumnya. Target high menyentuh +3, +5, +10, +15%, proksi ARA dan low menyentuh −3%, relatif terhadap penutupan sebelumnya. Evaluasi mensyaratkan harga acuan cocok, volume positif dan geometri harga sah. ARA mengikuti audit pembulatan V9/V10. Kasus tak terverifikasi tetap masuk penyebut tanpa kredit. Skor target kenaikan dibatasi agar tidak meningkat saat target makin jauh. Skor belum terkalibrasi.
- base memakai fitur V11. anom menambah skor baku log volume dan frekuensi terhadap 20 observasi sebelumnya, serta penanda keduanya minimal dua simpangan baku. full menambah prediksi Kronos untuk perubahan penutupan dan high, serta indikator ketersediaan. Data hilang diisi median pelatihan. Kronos-mini mendapat 27 dari 630 kombinasi tanggal dan saham yang lolos syarat 60 sesi berurutan, OHLCV dan nilai positif, acuan konsisten. Hanya 17 dari 400 baris evaluasi utama punya hasil Kronos. Perubahan hit Top 3 +5% dari 83 menjadi 82 belum cukup untuk menyimpulkan manfaat. Data prapelatihan model eksternal tidak diaudit untuk tumpang tindih.
- base, anom dan full memilih tiga kandidat masing-masing target, dengan skor terendah untuk down3 dan skor up5 untuk clean5. V10, V11, utility, fixed dan V12 memakai satu daftar per metode untuk semua target. V11 direproduksi dan dicocokkan dengan keputusan arsipnya. utility = skor +5% dikurangi 0,6 kali skor −3%. V12 mengambil maksimal tiga skor utility tertinggi, lalu menolak kandidat THIN, frekuensi di bawah 100 atau nilai di bawah Rp50 juta. Ambang utility 0,25 jika proporsi saham naik di bawah 35%, 0,15 jika di atas 50%, selainnya 0,20. fixed selalu 0,20. Ini heuristik riset. Presisi bersyarat selalu dibaca dengan cakupan. Interval selisih terhadap V10 menggunakan 5.000 bootstrap melingkar berpasangan blok 5 hari tanpa koreksi banyak pengujian.

## Reproduksi

Python 3.12, kerjakan di salinan. Jalankan berurutan.

```
python -m pip install -r requirements.txt
python v12.py
python evaluate.py
python sequence.py
python opening.py
python -m unittest -v test_v12
```

Hasil ada di results. Axera-V12-Backtest.csv memakai pecahan 0–1. predictions.csv memuat skor, label, dan pilihan. intervals.csv memuat interval selisih presisi. sequence.csv dan opening.csv memuat audit harga. Input tersimpan termasuk hasil inferensi agar pengujian dapat diulang tanpa unduhan. daily.py adalah dependensi V11.

Untuk mengulang inferensi opsional, siapkan direktori terpisah dengan model/kronos.py dan model/module.py dari https://github.com/shiyu-coder/Kronos serta model/__init__.py kosong. Letakkan config.json dan model.safetensors di weights/Kronos-mini serta weights/Kronos-Tokenizer-2k dari https://huggingface.co/NeoQuasar/Kronos-mini dan https://huggingface.co/NeoQuasar/Kronos-Tokenizer-2k . Cocokkan hash inputs/kronos_hashes.json sebelum menjalankan kode pihak ketiga. Gunakan torch 2.8.0 CPU, huggingface_hub 0.34.4, safetensors 0.8.0, einops 0.8.2 dan tqdm 4.70.2. Jalankan python kronos_run.py /path/to/source sebelum v12.py. Rata-rata lima sampel, seed 121, prediksi satu sesi. Bobot dan repositori eksternal tidak disertakan. Tidak ada koneksi broker, order atau sinyal live.
