# AXERA — Audit Saham ID, 30 Desember 2026 (WITA)
Status: **FAIL / BLOCKED** untuk V15 historical backtest. Tidak ada training, backtest, forecast, order, atau perubahan automation.

## Scope
Registry commit `e1ef9803ad139a2f9066f287bf87f5586efbd8bc` dari https://github.com/risan/saham-id. Periode 30 Okt 2023–28 Des 2026, 753 sesi dari arsip ringkasan IDX yang tersimpan dalam AXERA V6. Data di luar periode tidak dievaluasi. Audit read-only (bukan integrasi dataset). ZIP sumber dan referensi SHA256 ada di summary.json. Semua 991 file IDX diperiksa; 983 ticker memiliki observasi dalam periode, 8 tidak. Tidak ada data mentah harga disertakan di paket ini. Izin sumber Risan tidak berlaku otomatis bagi pengguna downstream; hak penggunaan AXERA perlu dipastikan sebelum integrasi, training atau redistribusi.

## Hasil
- 712.849 pasangan baris ticker-tanggal, semua cocok dengan referensi untuk volume, frekuensi dan foreign flow.
- 629.565 baris IDX dengan volume positif; HLC 100% tepat sama, 331.763 tanpa open positif (52,70%); 297.802 memiliki OHLC positif (bukan berarti semuanya konsisten).
- 16 baris OHLC dengan rentang harga tidak konsisten pada saham bervolume positif.
- Risan IDX tidak mengisi satu pun open kosong pada arsip AXERA. Yahoo memiliki kandidat open positif untuk 329.788 baris kosong; kandidat tidak terverifikasi dan tidak digunakan untuk mengganti data.
- 45 ticker delisting dalam registry; nol tanggal delisting terisi, 9 memiliki volume positif pada periode. Board snapshot bukan sejarah papan; tidak ada arsip suspensi eksplisit. IHSG 753 tanggal, hanya audited coverage, bukan akurasi nilai indeks.
- Aksi korporasi: 1.397 catatan dividen (446 ticker) dan 61 split (54 ticker) di periode. Jumlah catatan bukan bukti kelengkapan, ketepatan atau point-in-time; rights issue dll belum tervalidasi.
- Sampel lama tetap sama: 100 kode, 78 memenuhi kriteria likuiditas (termasuk overlap dengan 10 kode removed). 200 sampel sumber ketiga tidak diundi ulang. 191 kandidat Yahoo, 0 konfirmasi independen.
- Diagnostik Yahoo pada sampel tersebut menggunakan fraksi berdasarkan previous IDX dan normalisasi split bersumber repository; sumber ini bukan verifikasi independen ketiga. V6 sebagai referensi, bukan penggantian atas original V15 audit berbasis V8. Ambang lama tidak diubah. Cakupan, cakupan per ticker, >2 fraksi, dan konsistensi harga gagal. Source ketiga, corporate actions, dan board historis UNVERIFIED. Tidak ada pass formal.

## Berkas
- summary.json: seluruh agregat, hasil diagnostik terhadap ambang terkunci, dan hasil gate lama.
- ticker_audit.csv: private audit output (not published); the scripts regenerate it locally using authorized inputs.
- audit.py dan supplement.py: skrip reproduksi (audit.py lalu supplement.py; supplement mengoreksi field ex_date dividen dan menghitung diagnostik Yahoo).
- Reproduksi: siapkan ZIP snapshot sumber di /tmp/risan-full/source.zip, buat direktori /tmp/risan-full/out, jalankan dengan Python dari folder yang mempunyai axera-archives/Axera-ARA-Predictor-v6.zip dan axera-archives/AXERA-V15-Audit.zip. supplement membutuhkan pandas/numpy. Tidak menyertakan raw vendor dan model yang sudah dibekukan.
