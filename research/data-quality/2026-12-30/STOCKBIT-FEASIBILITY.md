# AXERA — Data Recovery / Stockbit feasibility
Tanggal: 30 Desember 2026 WITA
Status: BLOCKED untuk integrasi data dan backtest historis V15. Tidak ada perubahan model, gate, aturan, forecast, paper trading, atau automation.

## Pemeriksaan terbatas Stockbit
- Running Trade: dua uji sebelumnya berhasil pada Desember 2025 (satu contoh kontrol, satu anggota sampel 200 terkunci). Kalender Desember 2024 tidak mengizinkan pemilihan tanggal. Kalender Januari 2025 mengizinkan pemilihan, tetapi satu ticker yang diketahui bertransaksi pada 2 Januari menghasilkan "Data is not available". Karena itu batas cakupan aktual belum diketahui; jangan menyamakan tanggal selectable dengan data yang tersedia.
- Historical Data: berhasil mengakses dua sesi di Oktober 2023 dan tujuh sesi ticker/tanggal pada Desember 2024. Semua sembilan baris memiliki open positif ketika arsip IDX mencatat nol, dan high/low/close cocok dengan referensi. Ini demonstrasi kelayakan, bukan pengesahan harga atau dataset independen. Satu baris merupakan anggota daftar sampel 200 terkunci; harga harian cocok dengan Yahoo, tetapi belum ada bukti transaksi pertama untuk tanggal tersebut.
- Chartbit: interval 1 menit tampil pada uji sesi terkini. Interval dikembalikan ke 1 hari. Cakupan menit 2023–2024 belum terbukti. Tidak ditemukan opsi CSV pada menu yang diperiksa; opsi ekspor keseluruhan data tidak dapat dipastikan.
- Tanggal pada 200 sampel terkunci: 18 (2023), 118 (2024), 29 (2025), 35 (2026). 64 sampel berada pada 2025–2026, 61 memiliki kandidat Yahoo. Ini batas kalender potensial, bukan jumlah yang berhasil diverifikasi. Satu sampel Running Trade dari sesi sebelumnya cocok sementara; belum ada tambahan sampel transaksi pertama tervalidasi pada sesi ini.
- Dokumentasi Chartbit mengidentifikasi feed IDX. Independensi jalur pengolahan harga harian dan definisi opening belum dipastikan.
- Ketentuan Stockbit membatasi penggunaan pribadi/non-komersial dan melarang data mining/alat ekstraksi tanpa persetujuan tertulis. Tidak ada pengambilan massal, pemanggilan endpoint privat, ekspor mentah, atau integrasi data Stockbit. Laporan ini hanya menyimpan ringkasan hasil inspeksi dan temuan audit AXERA, bukan salinan baris mentah Stockbit.

## Diagnostik lokal (arsip V15/V6)
- 10 ticker gagal cakupan dalam audit V15 sebelumnya; semuanya memiliki cakupan OHLC lengkap Yahoo 0%. Sembilan kode memiliki status removed dalam stratum audit (bukan bukti resmi semua delisting); satu kode DEAL tidak. Total 2.058 sesi transaksi kehilangan OHLC Yahoo lengkap.
- Rincian jumlah sesi IDX: EDGE 541; MFIN 396; FREN 343; TELE 201; MASA 154; SBAT 144; TOYS 133; PRAS 71; DEAL 59; CNTX 16.
- Seluruh 16 baris IDX dengan inkonsistensi OHLC seluruh universe terjadi pada 16 Oktober 2026. Daftar: AGRS, AKPI, APLN, ARTO, ASDM, ASJT, ASLC, ASPR, ASRI, AUTO, BABY, BACA, BAIK, BANK, BAYU, BBHI. Pola terkonsentrasi pada satu tanggal; penyebab belum diketahui. APLN termasuk sampel QC 100.
- Jangan membuang tanggal/ticker atau menambal dengan asumsi. Minta ringkasan resmi yang dikoreksi atau transaksi reguler bertimestamp sebelum melakukan perubahan data.
- Pencarian terbatas sumber bebas akademis/GitHub belum menghasilkan arsip transaksi yang memenuhi persyaratan 2023–2024. Hasil yang ditemukan adalah data harian, sentimen, atau alat yang menggunakan Yahoo/IDX. Bukan bukti sumber yang memadai tidak ada di mana pun.

## Langkah berikutnya
1. Minta persetujuan tertulis Stockbit untuk mendapatkan data historis, definisi open, cakupan delisting, serta pemrosesan untuk penelitian/paper trading. Minta format ekspor/API resmi bila tersedia, termasuk sampel transaksi pertama 2023–2024. Tidak ada permintaan dikirim pada sesi ini.
2. Minta data atau koreksi resmi untuk tanggal anomali 16 Oktober 2026, dan data 10 ticker yang kehilangan cakupan. Jangan membayar tanpa persetujuan Boss.
3. Pertahankan 200 sampel terkunci dan ambang 98%; 9 tidak memiliki kandidat Yahoo dalam audit sebelumnya, sehingga tanpa penyelesaian secara sah tidak dapat lolos. Tetap perlu verifikasi aksi korporasi dan riwayat papan.
4. Rerun Quality Gate hanya setelah data benar-benar tersedia (tidak dilakukan pada sesi ini). V15 historis tetap ditangguhkan. Periode uji mundur 2021–Sep 2023 tidak diperiksa.

## Referensi
- https://stockbit.com/terms
- https://help.stockbit.com/id/article/chartbit-keunggulan-fitur-chartbit-untuk-melakukan-technical-analysis-1p6s38f/
- https://help.stockbit.com/id/article/fitur-running-trade-bagaimana-cara-akses-dan-apa-fungsinya-a709zr/
- https://stockbit.com/contact
- Arsip lokal AXERA-V15-Audit.zip: coverage.csv, exceptions.csv, third.csv; Axera-ARA-Predictor-v6.zip: data harian periode pengembangan. Audit Saham ID sebelumnya.
