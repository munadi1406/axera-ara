# AXERA ARA Predictor V2 · riset IDX
Tanggal observasi terakhir 21 Desember 2026. Target ranking harian 22 Desember 2026. Semua nilai peluang dan imbal hasil dalam berkas CSV berupa pecahan (0.05 berarti 5%), kecuali ret di kronos.json yang sudah dalam persen.

## Pemakaian
Buka today.csv untuk urutan peluang sentuh ARA (ara_p), peluang high mencapai +5% dan +10% dari penutupan sebelumnya (up5_p, up10_p), batas indikatif (cap), serta proporsi sentuh ARA dari 100 observasi historis terdekat (similar_ara_rate). Proporsi ini merupakan pembanding deskriptif, tidak independen dari data pelatihan. Model tidak mengeksekusi order. Harga acuan, aksi korporasi, suspensi dan papan aktual perlu dikonfirmasi pada sesi berjalan.

Dengan Python 3.12 dari folder ini, instal dependensi dan jalankan perintah berikut. Gunakan hanya file joblib dari sumber tepercaya.
```
python -m pip install -r requirements.txt
python train.py
python verify.py
python scalp.py
```
train.py melatih ulang dan menimpa keluaran. Untuk prediksi baru, tambahkan ringkasan sesi IDX lengkap ke daily/YYYY-MM-DD.json, perbarui sessions.json dan board_snapshot.json lalu jalankan python train.py --score. Opsi ini memakai model tersimpan dengan riwayat lengkap untuk analog. Angka analog historis saat --score dihitung dari rentang data tersedia sesuai skrip. verify.py khusus arsip pengujian semula. Kronos opsional, terpisah dari model inti. Gunakan repositori https://github.com/shiyu-coder/Kronos dan bobot Kronos-small serta Kronos-Tokenizer-base dari NeoQuasar di Hugging Face. Atur KRONOS_SOURCE ke folder repositori, KRONOS_WEIGHTS ke induk folder bobot dan jalankan python kronos_check.py BSML ALKA AIMS MGNA VICI KBLV PICO AREA ASPI RATU. Skrip ini khusus tanggal 22 Desember 2026. Proyeksi memakai 120 sesi, 3 sampel per ticker dan seed 42, hanya untuk sepuluh kandidat awal V1. Kronos belum diuji pada seluruh rentang. Bobot Kronos tidak disertakan.

## Protokol harian
- Ringkasan BEI, 750 sesi. https://www.idx.id/primary/TradingSummary/GetStockSummary?date=20261221&start=0&length=2000 . Urutan kolom ringkas mengikuti COLS pada ara_model.py. Kalender dari seri harian BMRI.JK, dicocokkan dengan tanggal respons bursa. Arsip saham papan utama, pengembangan, ekonomi baru disaring dengan snapshot terakhir. Risiko bias perubahan papan dan saham yang keluar dari bursa. Harga minimal 50, transaksi pada hari fitur, aktif minimal 15/20 hari, median nilai transaksi 20 sesi sebelumnya minimal Rp250 juta. Acuan yang berubah pada sesi target dikeluarkan dari evaluasi. Ini bisa menimbulkan bias.
- Label sentuh ARA memakai high sama dengan batas estimasi, volume positif. Harga acuan hingga 200 memakai 35%, hingga 5000 memakai 25%, selebihnya 20%, dibulatkan ke bawah sesuai fraksi pada batas. Periksa https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan . Papan khusus dan akselerasi tidak dimodelkan.
- Prediksi rata-rata LightGBM dan CatBoost, kalibrasi logistik atas logit pada 60 sesi sesudah pelatihan. Model ARA dilatih ulang setiap 20 sesi pada 3 blok terakhir (ara_p). frozen memakai model blok pertama sepanjang 60 sesi. Model +5% dan +10% juga tetap sepanjang pengujian. Sesudah evaluasi, model untuk penggunaan berikutnya dilatih ulang memakai seluruh rentang dengan 60 hari terakhir untuk kalibrasi. Model tiap target berdiri sendiri. Selisih peluang antar target bukan distribusi gabungan.
- evaluation.json memuat hasil V1 tersimpan (model.joblib, metrics.json), model tetap V2, V2 berjalan, peringkat kenaikan kemarin (ret1), dan momentum. oos.csv memuat prediksi sebelum hasil tiap sesi. Data uji sama dengan V1 dan sudah pernah ditinjau ketika merancang V2. Perlu pengujian prospektif baru. Nilai AUC mengukur urutan relatif. Hasil ARA dan momentum tidak menghitung keuntungan. 
- Analogi historis memakai 100 tetangga terdekat dalam kelompok batas yang sama, delapan indikator distandarisasi dengan median dan rentang antarkuartil. Saham atau hari yang sama dapat muncul beberapa kali di kelompok tetangga.

## Eksperimen intraday
Data Yahoo Finance chart interval 5m range 60d. Sampel berdasarkan daftar saham saat riset dan ketersediaan data. Tidak mewakili seluruh BEI historis. Waktu lokal WITA. Volume pembukaan sering nol sehingga fitur memakai tiga bar 10.05–10.20. Harga rata-rata berbobot volume memakai pendekatan typical price dari tiga bar. Model logistik memprediksi TP tercapai lebih dahulu dalam 12 candle berikutnya. Entry simulasi pada pembukaan 10.20 ditambah satu fraksi. Target +2% dibulatkan ke atas, stop -1% dibulatkan ke bawah. Jika keduanya tersentuh dalam candle yang sama, stop didahulukan. Exit waktu di penutupan bar terakhir 11.20. Simulasi mengurangi lagi satu fraksi saat keluar, fee beli 0,15% dan jual 0,25%. Tidak memodelkan antrean, pengisian parsial, atau batas eksekusi nyata. Bar yang hilang atau pembukaan tak aktif dapat membuat sampel terseleksi menggunakan ketersediaan data sesudah sinyal. Harga keluar akhir dapat stale bila volume nol.
scalp_metrics.json mencatat hasil 20 sesi terakhir. scalp_test.csv memuat simulasi tiap transaksi dan scalp_examples.csv berisi seluruh contoh. Keluaran top3 merupakan rata-rata aritmetika per transaksi, tanpa compounding. Model scalp.joblib dilatih ulang setelah uji dan khusus eksperimen. Jangan menyamakan estimasi model ini dengan peluang ARA harian.

## Perbandingan berpasangan
Jalankan python audit.py sesudah pelatihan. paired.json menampilkan selisih total hit V2 berjalan terhadap V1, dengan interval persentil bootstrap dari 5.000 pengambilan ulang 12 blok berisi lima sesi berturut-turut. Interval ini bersifat eksploratif mengingat jumlah blok kecil dan kondisi pasar berubah.

## Uji biaya
python sensitivity.py memutar ulang 60 kandidat yang sama tanpa melatih ulang model dan menyimpan sensitivity.json. Kunci berurutan memuat jumlah fraksi slippage per sisi, biaya beli, biaya jual. Harga TP dan stop dihitung kembali dari harga masuk tiap skenario. Hasil rata-rata negatif bahkan tanpa biaya. Modul scalping tidak layak dipakai sebagai sinyal transaksi berdasarkan sampel ini.

## Berkas tambahan
- check_models.py memeriksa bahwa model tersimpan dapat dimuat dan menghasilkan probabilitas yang valid. summary.py menampilkan metrik evaluasi.
- export.py menghasilkan CSV ringkas untuk tanggal asli satu folder di atas folder ini. Tanggal nama berkas dan judul kolomnya tetap sehingga jangan dipakai untuk tanggal lain tanpa penyesuaian.
- Data intraday berasal dari https://query1.finance.yahoo.com/v8/finance/chart/BMRI.JK?range=60d&interval=5m dengan simbol diganti untuk setiap saham. Sebanyak 313 berkas diperiksa, 309 ticker memiliki setidaknya satu contoh yang lolos. Bobot Kronos, order book, broker summary, dan berita tidak masuk model harian.
