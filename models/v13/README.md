# AXERA V13 | Riset entry intraday

**Keputusan 29 Desember 2026 WITA — WAIT.** Empat waktu sinyal pada daftar V12 menghasilkan rerata bersih negatif. Tidak ada kandidat V12 dengan estimasi nilai harapan positif. Pertahankan model lama untuk riset. Validasi prospektif 30 sesi tetap terpisah. Tidak ada order, koneksi broker atau data live.

## Cara membaca hasil

- results/Axera-V13-Backtest.csv merangkum percobaan. Semua return berbentuk pecahan. net_per_fill adalah rata-rata atas posisi simulasi yang terisi dan memiliki hasil. net_per_pick memasukkan no_fill sebesar nol serta penalti 3% untuk data tidak lengkap. Penalti adalah asumsi. Perhitungan ini tidak mengukur hasil portofolio.
- V12 berarti seluruh kandidat lama sebelum syarat V13 diterapkan. Pada 40 sesi 27 Oktober–21 Desember 2026, V12 memilih 45 kombinasi saham dan tanggal dalam 26 sesi. Empat waktu menghasilkan 177 observasi berulang. Jangan menjumlahkannya sebagai transaksi independen. matched membatasi perbandingan ke 43 kandidat dengan empat waktu tersedia. volume_confirmed mensyaratkan volume positif pada candle sinyal terakhir. Hanya 3 dari 45 baris pukul 10.05 lolos. Volume pembukaan nol bisa merupakan keterbatasan penyedia data.
- V12_gate memerlukan estimasi bersih positif, skor keterisian minimal 25%, skor pullback di bawah 50%, gap di bawah 5% dan jarak ke batas atas minimal 6%. Tidak ada sinyal V12 yang lolos. all_gate pada panel luas hanya menghasilkan dua sinyal, satu hasil tidak diketahui. Bukti ini tidak memadai untuk pemakaian nyata. V12_gap_5 menunjukkan gap minimal 5% menurut open candle pertama, yang bisa berbeda dari pembukaan resmi.
- adaptive memilih satu waktu sebelum sesi berdasarkan rerata per pilihan pada data V12 terdahulu dengan hasil diketahui, setelah minimal sepuluh hari aktif. Bandingkan dengan same_days saja. Angka menit nol menandai pilihan berubah. Hasil adaptif 7 posisi terisi dari 28 percobaan, rata-rata −0,60% per posisi.
- results/V12-detail.csv memuat ticker, tanggal, menit k sejak 10.00 WITA, skor dan hasil. Waktu sinyal 10.05, 10.10, 10.15 dan 10.30, dengan simulasi entry 5 menit kemudian. TP model dihitung dari entry, bukan harga penutupan kemarin.

## Metode dan batas

Arsip V8 berisi candle Yahoo lima menit dari 748 saham dan ringkasan harian IDX. Papan memakai snapshot 21 Desember. Panel sinyal berisi 106.841 observasi dari 745 ticker selama 59 tanggal. Tanggal 16 Oktober tidak memiliki sinyal yang memenuhi syarat. Risiko seleksi, perubahan papan dan bias survivorship tetap ada. Asal shortlist ada di arsip V12. Periode ini sudah pernah dieksplorasi, sehingga hasilnya retrospektif. Tiga tanggal tambahan setelah 21 Desember tidak diuji karena di luar arsip candle.

Empat model gradient boosting dilatih ulang per blok sepuluh sesi menggunakan hari sebelumnya saja. Sisakan 40 tanggal terakhir untuk pengujian berjalan. Fitur meliputi gap aktual, perubahan sejak buka, jarak batas atas, koreksi dari puncak, posisi dalam rentang, nilai transaksi, volume terakhir dan data sesi lalu. Tidak ada data setelah batas candle dalam fitur. p_pull memprediksi low turun minimal 2% dari harga sinyal dalam 15 menit berikutnya jika tiga bar berikutnya bervolume positif. p_fill memprediksi keterisian proksi. p_win memprediksi TP lebih dahulu dalam 30 menit untuk posisi terisi yang hasilnya diketahui, termasuk timeout sebagai gagal TP. p_ev memprediksi hasil per percobaan dengan penalti. Nilai ini estimasi model. Ambang keputusan bersifat heuristik.

Pada V12, 68/171 pengamatan yang bisa dinilai mengalami pullback, 9/51 posisi terisi mencapai TP, 22 stop dan 20 timeout. Rata-rata skor TP 21,17% versus realisasi simulasi 17,65%. Lihat quality.csv untuk Brier dan average precision per blok pada panel luas. Pembanding Brier memakai rata-rata label data latih. Sampel V12 kecil dan saling tumpang tindih.

Simulasi satu lot, fee beli 0,15% dan jual 0,25%, satu fraksi merugikan tiap sisi. Volume bar minimal 10.000 saham. Gunakan open bar entry ditambah slippage selama masih dalam rentang bar, di bawah estimasi batas ARA dan maksimal 1% di atas sinyal. Keterisian memakai data satu bar penuh untuk label retrospektif, tanpa bukti antrean. TP +5% dibulatkan ke atas, SL −3% dibulatkan ke bawah dengan fraksi harga acuan. Saat dua level tersentuh bersama dahulukan SL. Abaikan TP pada candle entry, tetap perhitungkan SL. Gap turun dijual pada nilai lebih rendah antara stop dan open dikurangi slippage. Penalti slippage dapat membawa harga simulasi di bawah low. Keluar setelah enam bar termasuk entry. Candle kosong atau exit tak likuid bisa menghasilkan unknown. Stress memakai jeda 15 menit, dua fraksi, volume minimal 20.000 serta fee 0,25% dan 0,35%. Harga batas memakai estimasi lebih rendah dari dua pendekatan pembulatan V9. Referensi mekanisme umum https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan

## Reproduksi

Gunakan Python 3.12 pada salinan kerja. Input ringkas telah disertakan. extract.py opsional untuk membentuk ulang dari ZIP asli V8 dan V12 pada lokasi relatif yang tercantum di skrip. Gunakan joblib hanya dari sumber tepercaya.

```
python -m pip install -r requirements.txt
python engine.py
python train.py
python report.py
python -m unittest -v test_engine
```

Model tersimpan per tanggal awal blok. train.predict menerima tabel fitur yang disiapkan sesuai engine.signal dan data prior. results/panel.csv.gz dan results/oos.csv.gz dibentuk ulang saat menjalankan skrip. Keduanya dikecualikan dari paket untuk menghemat ukuran. MANIFEST.json mencatat hash SHA256 isi paket.
