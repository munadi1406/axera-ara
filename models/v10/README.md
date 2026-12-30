# AXERA V10 | Pemeringkatan adaptif harian

Riset offline per 29 Desember 2026 WITA. V10 memakai himpunan Top 10 V4 kemudian mengurutkannya kembali. Tujuan utama adalah memperbaiki presisi Top 3 terhadap V9 sambil mempertahankan cakupan Top 10 V4. Hasilnya belum memenuhi tujuan peningkatan Top 3. Pertahankan model acuan. Tidak ada akses broker, transaksi atau perubahan pada validasi 30 sesi.

## Hasil

| Periode utama 29 Sep–21 Des 2026 | Top 1 /60 | Top 3 /180 | Top 5 /300 | Top 10 /600 |
|---|---:|---:|---:|---:|
| V3 |16|43|54|83|
| V4 |13|42|54|86|
| V9 |18|44|55|75|
| Bobot sama, bebas |17|43|58|81|
| Bobot sama, terkunci |17|43|58|86|
| Adaptif bebas |17|44|57|81|
| V10 |17|44|57|86|

42.740 pasangan saham dan sesi. Selisih Top 3 V10 terhadap V9 nol dengan interval bootstrap 95% −6 sampai +7 hit. V10 mengungguli V9 pada 2 hari, tertinggal pada 3 hari dan seri pada 55 hari. Terhadap bobot sama terkunci hanya ada tambahan satu hit pada satu hari. Dari 180 pilihan V10, 89 masuk tier THIN dan 16 berlabel tidak pasti. Pada 40 sesi terakhir, V10 memperoleh 20/120, sama dengan bobot tetap terkunci. Kenaikan jumlah hit Top 10 terhadap V9 berasal dari pemilihan daftar V4.

Uji tambahan 22, 23 dan 28 Desember 2026 memakai 2.090 baris. V10 1/9, V9 2/9, V3 dan V4 masing-masing 1/9 pada Top 3. Ketiga tanggal ini direkonstruksi setelah sesi selesai. Versi produksi V3/V4 pada blok tambahan memiliki pelatihan sampai periode yang lebih baru dibanding skor validasi utama. Jangan menyatukan hasilnya dengan uji utama atau menghitungnya sebagai sesi prospektif.

## Metode

- V3/V4/V9 berasal dari prediksi historis yang disertakan bersama V9. Untuk tiga tanggal tambahan, rebuild.py memakai model produksi V3/V4 dari V8 dan model V9 tetap fold1. Snapshot papan 21 Desember dipakai sepanjang panel. Ada risiko bias historis dan perubahan papan. Setiap skor diubah menjadi 1/(3+peringkat) per hari, dengan urutan ticker sebagai pemecah seri.
- Breadth adalah porsi saham naik di antara baris aktif dengan referensi dan penutupan positif pada tanggal fitur. Kategori lemah di bawah 35%, kuat di atas 50%, sisanya netral. Tiap model mulai berbobot 1/3. Ambil maksimal 20 hasil sesi sebelumnya. Sesi dengan kondisi sama berbobot 1, lainnya 0,5. Setiap pilihan Top 3 sebelumnya dihitung dua kali bila tier likuiditasnya sama dengan kandidat. Dengan H hit dan N pilihan tertimbang, p=(H+3)/(N+15). Bobot dinormalisasi dengan softmax(4p). Semua parameter heuristik dan belum divalidasi prospektif.
- V10 memberi bonus tetap satu poin kepada Top 10 V4. Skor gabungan sebelum bonus maksimum 0,25. adaptive_free menghilangkan bonus. equal dan equal_locked memakai bobot sama tanpa dan dengan bonus. Skor hanya untuk mengurutkan saham.
- Harga tertinggi sesi target dibandingkan dua estimasi batas ARA seperti V9. Data tidak konsisten, tanpa volume, referensi berbeda dan kasus yang menyentuh batas pembulatan ambigu tidak memperoleh kredit dan tetap masuk penyebut. Ini proksi berbasis data harian. Tidak ada arsip lengkap batas resmi, jaminan antrean terisi atau simulasi imbal hasil. Periode utama sudah pernah diteliti. Interval menggunakan 5.000 bootstrap berpasangan dengan blok melingkar 5 sesi tanpa koreksi untuk banyak perbandingan.
- calibration.csv menaksir frekuensi hit konservatif per kelompok peringkat, mulai sesi ke-21, memakai riwayat sebelumnya dan penyusutan setara 10 sampel ke rata-rata Top 10 yang dihaluskan. Brier rata-rata tertimbang pada 40 hari terakhir 0,09518 dibanding 0,09642 untuk rata-rata Top 10. Nilai lebih rendah lebih baik. Ini diagnostik agregat dari data lama, bukan probabilitas live per ticker.

## Reproduksi dengan Python 3.12

Jalankan dari salinan direktori ini. Skrip menulis ulang hasil lokal. Untuk replay dari panel, cukup numpy dan pandas. Untuk membangun ulang panel gunakan seluruh dependensi dan hanya muat model joblib tepercaya. Periksa SHA256 berkas TEPAT sebelum menjalankan bila arsip berpindah tangan.

```
python -m pip install -r requirements.txt
python ensemble.py
python report.py
python -m unittest -v test_v10
python score_v10.py example.csv
```

Untuk merekonstruksi panel dari artefak V9 dan arsip harian, jalankan python rebuild.py sebelum ensemble.py. Modul model.py, model_v4.py, prepare.py dan rank.py dipakai sebagai dependensi. Jangan jalankan pelatihan ulang modul tersebut. results/predictions.csv.gz dan results/fold1.txt adalah input V9. results/replay.csv.gz menyimpan skor per kandidat, bobot dan label. results/top10.csv memuat pilihan harian. results/Axera-V10-Backtest.csv memakai presisi dalam pecahan 0–1. results/paired.csv memuat selisih jumlah hit. main mencakup 60 hari, warm 40 hari terakhir, extra 3 sesi terpisah. Baris per kondisi pasar adalah bagian dari main.

Contoh score_v10.py menerima satu penampang lengkap skor komponen sebelum hasil diketahui. Gunakan kolom seperti example.csv dan tanggal ISO. Parameter --history menerima riwayat replay yang sudah diselesaikan. Skrip mengabaikan hasil pada atau setelah tanggal target. Tanggal dan kelengkapan data pasar harus diverifikasi di luar skrip. Panel bawaan berakhir pada 28 Desember. Tidak ada pembaruan otomatis.
