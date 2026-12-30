# AXERA V14 | Uji strategi intraday, 29 Desember 2026 WITA

## Keputusan riset

WAIT. Tidak ada parameter yang lolos syarat hasil bersih positif pada skenario dasar dan stres di 12 pemilihan strategi per blok. Angka di bawah adalah simulasi diagnostik jika strategi tetap dijalankan. Tidak ada transaksi sungguhan. Validasi prospektif lama tidak berubah.

| Strategi adaptif | Percobaan | Terisi dan terukur | Positif | Rata-rata bersih per posisi | Per percobaan |
|---|---:|---:|---:|---:|---:|
| Breakout |120|66|15|−0,99%|−0,62%|
| Mean reversion |120|53|14|−1,62%|−0,92%|
| Pantulan setelah pullback |120|62|16|−2,01%|−1,14%|

Pada daftar V12 terpisah hanya ada 5, 4 dan 15 percobaan untuk masing-masing strategi dalam urutan tabel. Masing-masing menghasilkan 4, 1 dan 9 posisi terukur. Ketiganya negatif. Tidak cukup untuk memilih strategi. Emiten dan tanggal dapat tumpang tindih.

## Data dan aturan

- Arsip V8 memuat 901.203 baris lima menit dari 748 ticker, 29 September sampai 21 Desember 2026. Ringkasan harian IDX menjadi sumber acuan dan arsip Yahoo menyediakan candle. Snapshot papan 21 Desember dipakai secara historis, sehingga ada risiko bias seleksi dan perubahan papan. Hari tanpa bar yang layak tidak otomatis menghasilkan sinyal. Pengujian retrospektif ini menggunakan periode yang telah diteliti sebelumnya.
- Papan Utama, Pengembangan dan Ekonomi Baru, penutupan sebelumnya minimal Rp50, nilai sebelumnya minimal Rp50 juta, referensi sesi cocok. Evaluasi pukul 10.10 sampai 10.30 WITA setiap lima menit setelah candle selesai. Volume terakhir minimal 10.000 saham, fraksi maksimal 1% harga, ruang menuju batas atas minimal 6%. Data volume candle pembukaan bisa nol, sehingga hanya rentang dan harga pembukaannya yang dipakai. Tidak ada order book historis.
- Breakout mensyaratkan candle hijau menutup di atas puncak sebelumnya sejak buka. Rebound mensyaratkan penurunan minimal 2% dari puncak sebelumnya lalu candle hijau menguat dari penutupan bar sebelumnya dan kembali setidaknya ke harga acuan tanpa melampaui puncak. Mean reversion mensyaratkan penutupan bar sebelumnya minimal 2% di bawah acuan lalu candle hijau naik tetapi masih di bawah acuan. Prioritas pada candle yang sama mengikuti urutan ini.
- Ambil sinyal pertama per ticker, tanggal dan strategi. Panel luas mengambil tiga sinyal paling awal per hari per strategi, lalu nilai transaksi hari sebelumnya terbesar dan urutan ticker sebagai pemecah seri. Panel V12 menguji semua sinyal yang cocok dengan daftar pilihan V12. Aturan tidak menggabungkan posisi antarmetode.
- 48 kombinasi per strategi. TP 1/2/3/5%, SL 1/1,5/2/3%, durasi 15/30/60 menit. Pelatihan diawali 20 sesi lalu diperluas setiap 10 sesi. Pengujian 40 sesi mulai 27 Oktober. Setiap blok memilih parameter dengan hasil terendah antara dua skenario setinggi mungkin, minimal 10 posisi terukur dan delapan hari sinyal. Jika tidak ada yang memenuhi jumlah minimum, tetap tampilkan pilihan diagnostik tanpa meloloskannya. Pembanding tetap TP 5%, SL 3%, 30 menit. Tidak satu pun dari 144 kombinasi tetap menghasilkan rata-rata positif dalam skenario dasar, termasuk saat kasus tak terukur dihitung nol.
- Entry satu lot pada pembukaan bar lima menit setelah waktu sinyal, ditambah satu fraksi. Tolak jika naik lebih dari 1% dari sinyal, melebihi high, mencapai estimasi batas ARA atau volume bar kurang dari 10.000 saham. Batas menggunakan nilai terendah dari pembulatan V13. Volume dan high bar entry dipakai sebagai proksi keterisian setelah kejadian, sehingga tidak membuktikan eksekusi. Fee beli 0,15%, jual 0,25%. Kurangi satu fraksi pada exit. SL didahulukan untuk dua batas dalam satu bar. TP bar entry diabaikan. Stop saat gap memakai harga yang lebih rendah antara open dan stop. Slippage dapat membuat harga jual simulasi lebih rendah dari low. Exit berdasarkan close apabila durasi habis. Stres memakai jeda 15 menit, dua fraksi, volume 20.000, fee 0,25% dan 0,35%. Jeda berbeda dapat mengubah sampel keterisian.
- net_fill hanya mencakup posisi terukur. net_pick memasukkan nol untuk tidak terisi dan penalti asumsi −3% untuk bar hilang atau hasil tidak pasti. zero_unknown memakai nol sebagai pembanding. Interval 95% memakai 5.000 bootstrap blok melingkar lima hari atas hasil per percobaan, tanpa koreksi pengujian berulang atau pemilihan ulang parameter. costs.csv menghapus fee lalu slippage secara aritmetis pada jalur dan waktu exit yang sama. Ini diagnostik biaya, bukan simulasi eksekusi ulang.

## Reproduksi

Di salinan kerja dengan Python 3.12, jalankan berurutan.

```
python -m pip install -r requirements.txt
python strategy.py
python evaluate.py
python audit.py
python -m unittest -v test_strategy
```

Input ringkas disertakan. extract.py hanya dibutuhkan untuk membangun ulang input dari ZIP V8 dan V12. engine.py berasal dari V13. results/Axera-V14-Backtest.csv berisi hasil agregat. broad berarti panel luas, walk berarti parameter dipilih dari sesi sebelumnya, fixed berarti parameter pembanding. Return memakai pecahan 0–1. results/grid_summary.csv mencakup seluruh kombinasi, selection.csv mencatat keputusan tiap blok, trials.csv mencatat hasil per sinyal. Waktu k adalah menit sesudah 10.00 WITA. Semua skrip bekerja offline.
