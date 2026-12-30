# AXERA V9 | Riset pemeringkatan ARA harian

Eksperimen offline per 29 Desember 2026 WITA. Tujuan utamanya mengukur presisi tiga kandidat teratas per sesi. Model menghasilkan skor urutan tanpa kalibrasi probabilitas. Tidak ada koneksi broker atau transaksi. Seluruh uji prospektif lama tetap terpisah.

## Cara menjalankan

Pakai Python 3.12 dan dependensi dalam requirements.txt. Jalankan dari direktori ini.

```
python -m pip install -r requirements.txt
python rank.py
python evaluate.py
python -m unittest -v test_v9
python score.py example.csv
```

rank.py membangun ulang fitur dari arsip dan membuat test.pkl lokal untuk evaluate.py. Hanya gunakan cache pickle yang Anda buat sendiri. Jalankan di salinan kerja karena hasil di results akan ditulis ulang. example.csv berisi fitur satu sesi historis. score.py menerima CSV dari proses pembentukan fitur identik, dengan satu baris per kandidat yang sudah disaring dan 37 kolom fitur sesuai rank.F ditambah date, ticker, tier dan close. Pemeriksaan tanggal internal tidak membuktikan asal atau kesegaran data. Gunakan model fold1 untuk benchmark tetap. File model.py merupakan salinan dependensi pembentukan fitur V3 dari paket V8. Jangan menjalankannya sebagai skrip pelatihan.

## Rancangan

- Data harian dari arsip V8, 753 tanggal. Gunakan panel label mulai Januari 2024 sampai 21 Desember 2026. V3 dan V4 memakai prediksi uji tersimpan. Semua versi dibandingkan pada pasangan tanggal dan ticker yang sama. Data fitur berakhir sebelum tanggal target.
- LightGBM LambdaRank, grup per tanggal, 75 pohon, 12 daun, truncation 6. V9 tetap memakai 647 sesi latih sebelum 29 September. V9_walk memperluas data pelatihan setiap 20 sesi uji dengan hasil yang saat itu sudah tersedia. Tanggal awal uji tiap blok adalah 29 September, 27 Oktober dan 24 November 2026. Tidak memakai hasil satu blok untuk mengubah parameter.
- Pembanding memakai prosedur latih masing-masing. Periode uji 60 hari ini sudah dieksplorasi di versi sebelumnya. Pengujian ini bersifat retrospektif. Snapshot papan per 21 Desember 2026 untuk seluruh periode berisiko menimbulkan bias historis dan survivorship. Arsip batas resmi per saham per hari belum tersedia.
- Audit label membandingkan fraksi di harga batas dengan fraksi di penutupan sebelumnya, mengikuti analisis sensitivitas V8. Jika harga tertinggi mencapai batas lebih rendah saat estimasi berbeda, hasil ambigu. Referensi tidak cocok, data hilang, tanpa volume, harga tidak konsisten atau melampaui kedua batas juga tidak dinilai. Estimasi yang cocok tetap proksi. Informasi mekanisme IDX tersedia di https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan
- Hanya baris berlabel layak dipakai saat melatih. Peringkat uji ditetapkan sebelum melihat status label. Kasus tak pasti tidak mendapat kredit dan tetap masuk penyebut Top K. Recall dan average precision memakai kejadian yang dapat dinilai. AP dihitung lintas sesi sehingga perbedaan skala skor antarblok dapat memengaruhi AP.
- results/Axera-V9-Backtest.csv memuat presisi, recall dan AP dalam pecahan 0–1. Baris without_ menguji ulang dengan menghapus satu kelompok fitur. features.csv memuat perubahan jumlah hit Top 3 setelah mengacak satu fitur dalam tanggal sama sebanyak tiga pengulangan. Delta positif berarti hit berkurang saat diacak. Korelasi fitur dan variasi sampel membatasi interpretasi. Tidak ada pemilihan ulang model dari hasil ini.
- paired.csv memuat selisih hit dan interval persentil 95% dari 5.000 bootstrap berpasangan dengan blok melingkar lima hari. predictions.csv.gz memuat semua kandidat. top10.csv memuat rincian peringkat. audit.csv merangkum label per blok. Seluruh hasil mengukur sentuhan ARA dan tidak menyimulasikan harga eksekusi, biaya atau laba.

## Hasil 60 sesi, 29 September–21 Desember 2026

Dari 42.740 baris, 42.516 lolos audit proksi dan 311 menyentuh batas estimasi. Sebanyak 194 baris gagal pemeriksaan data atau referensi dan 30 ambigu akibat pembulatan.

| Model | Top 1 /60 | Top 3 /180 | Top 5 /300 | Top 10 /600 |
| --- | ---: | ---: | ---: | ---: |
| V3 | 16 | 43 | 54 | 83 |
| V4 | 13 | 42 | 54 | 86 |
| V9 | 18 | 44 | 55 | 75 |
| V9 walk-forward | 15 | 43 | 56 | 78 |

Selisih Top 3 V9 terhadap V3 sebesar satu hit, dengan interval 95% dari −7 sampai +9. Di Top 10 V9 kehilangan delapan hit terhadap V3. Dalam segmen MID dan LIQUID, Top 3 V9 memperoleh 28 hit, V3 26 dan V4 29. Menghapus kelompok likuiditas menurunkan Top 3 V9 dari 44 ke 39. Menghapus kelompok batas harga menurunkannya ke 40. Ini hasil diagnostik pada periode yang sama. Pertahankan acuan lama sampai ada bukti baru di luar sampel.
