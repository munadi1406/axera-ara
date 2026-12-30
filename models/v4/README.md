# AXERA ARA Predictor V4 — 28 Desember 2026
**Research-only / challenger. Bukan sinyal beli, bukan order otomatis, bukan sistem trading tervalidasi.** V3 tetap pembanding. V4 dibuat untuk memperbaiki ranking ARA dan disiplin evaluasi, bukan untuk mengejar skor yang terlihat baik saja.

## Quick start
Python 3.12, paket sesuai requirements.txt. Ekstrak dan masuk ke folder v4.
```
python -m pip install -r requirements.txt
python -m unittest test_model.py test_v4.py
python model_v4.py --score-only
python ledger_v4.py report
```
Output: `output/screen_v4_latest.csv` (semua ticker), `shortlist_v4_broad.csv`, `shortlist_v4_mid_liquid.csv`. Kolom *_p adalah fraksi probabilitas model (0.10 = 10%). Standalone CSV memiliki kolom *_pct dalam persen. Kolom v3_up5_p, v3_up10_p, v3_up15_p adalah skor V3 saja, bukan prediksi kenaikan baru oleh V4. ARA berarti high sesi mencapai batas cap terhitung, bukan return yang bisa diperoleh dari entry. Tidak ada biaya atau fill untuk label ARA.

## Model dan data
- Data IDX EOD yang diwarisi dari V3: 753 sesi hingga 28 Desember, 946 ticker pada inventaris akhir, 698 mendapat skor, 248 abstain. Cakupan eligibility sama dengan V3, jadi perbandingan tidak menguntungkan V4 dengan menambah universe.
- 90 fitur kausal (V3: 52): progres ke ARA, frekuensi transaksi, kejadian ARA sebelumnya, aktivitas 5/20/60 sesi, percepatan momentum dan likuiditas, kompresi volatilitas, ranking relatif di tier yang sama, regime pasar. Hanya data sampai tanggal fitur dipakai. Uji prefix invariance membandingkan rekalkulasi tanpa bar masa depan pada data sintetis.
- Dua kandidat: direct ARA classifier dan cascade P(+15%) x P(ARA | +15%), HistGradientBoosting, bobot recency bounded, regularisasi, calibration logistic per tier. Pilihan campuran 0%, 50%, 100% cascade ditentukan pada selection block lebih awal. Objective 50% precision Top3 + 30% precision Top10 + 20% average precision. Seleksi menghasilkan **0% cascade**. Model direct yang digunakan; cascade disimpan sebagai eksperimen, tidak diklaim memberi peningkatan.
- V4 khusus ARA. Skor tambahan +5/10/15% tetap dari V3; karena model berbeda, tidak diasumsikan konsisten/monoton antara V4 ARA dan target V3. 
- Papan dan historical corporate action: snapshot papan saat ini bukan sejarah point-in-time. Harga referensi besok belum diketahui; label hanya diverifikasi bila referensi aktual cocok dan high masuk batas wajar. Tidak ada label valid untuk regimen harga rendah/papan khusus yang belum tervalidasi; 248 abstain. Tier THIN selalu WATCH_THIN_NO_EXECUTION; potensi antrean dan likuiditas bukan model eksekusi.
- Statistik dari sumber resmi IDX, bukan data live. Sumber: https://www.idx.id/primary/TradingSummary/GetStockSummary?date=20261228&start=0&length=2000 ; https://www.idx.id/primary/ListedCompany/GetCompanyProfiles?start=0&length=2000 . Aturan ARA: https://www.idx.id/id/produk-layanan/jam-dan-mekanisme-perdagangan . Kalender: https://www.idx.id/id/berita/jadwal-libur-bursa ; sesi 28–30 Des 2026 juga dilaporkan di https://market.bisnis.com/read/20261228/7/2032407/catat-jadwal-libur-perdagangan-bursa-efek-bei-akhir-2026-dan-awal-2027 .
- Kronos adapter, Time Machine 5m, dan gate stale snapshot tetap modul eksperimental V3, tidak diklaim mendapat peningkatan/integrasi baru. Model Kronos/OB belum mendapat sumber/weights tervalidasi; Time Machine V3 tidak profitable setelah fee, sehingga entry otomatis tetap OFF.

## Evaluasi
Lihat REPORT.md dan output/v4_metrics.json. Pemilihan campuran dilakukan sebelum 29 Sep–21 Des (60 sesi test). Periode tersebut pernah diperiksa pada pekerjaan V2/V3, jadi perbandingan ini retrospective, bukan independent untouched holdout. Data target di dalam test tidak dipakai untuk pelatihan/calibration benchmark V4. Evaluasi exact common universe: 42.740 kandidat, 42.732 label valid, 341 ARA. Kandidat label tidak valid tetap dihitung konservatif sebagai bukan hit dalam precision shortlist. Bootstrap blok 5 sesi untuk perbedaan hit, deskriptif dan bukan jaminan statistik.
- Model deployment berbeda dari benchmark: refit dengan complete target data sampai 28 Des; jangan mengganti forecast lama atau memperlakukan deployment model sebagai model test.
- Risk gate: hanya Top3 MID/LIQUID, minimum 30 picks di 15 hari dan lower bound Wilson 95% >=15% pada calibration. Threshold 5% menghasilkan 32/174 pada test (18,39%, lower 13,34%). **Tidak lolos** kriteria lower 15%; priority gate dinonaktifkan, meski calibration deployment mengusulkan 10%. Semua status riset WATCH/WAIT. Interval bin kalibrasi dalam metrics hanya deskriptif, tidak mengukur uncertainty setiap saham.
- V3 tetap baseline; V4 challenger. Hasil retrospektif tidak menunjukkan superiority konsisten.

## Protokol prospektif (jangan retrain/revisi forecast lama)
Forecast 29 Desember sudah disimpan di output/ledger_v4 dengan hash model dan CSV, serta mencocokkan baseline V3 yang dibuat sebelum sesi. Hash membuktikan konsistensi file, bukan external trusted timestamp. Sebelum setiap hari bursa, pastikan semua EOD terbaru sudah tersedia dan tanggal target benar-benar sesi berikutnya menurut kalender IDX, termasuk hari libur:
```
python refresh.py --date YYYY-MM-DD  # setiap sesi yang belum diingest, setelah selesai
python model_v4.py --score-only
python ledger_v4.py freeze --target YYYY-MM-DD --calendar-verified
# sesudah sesi selesai, fixture daily target diingest:
python ledger_v4.py evaluate --target YYYY-MM-DD
python ledger_v4.py report
```
Ledger menolak forecast setelah pre-opening 09.45 WITA, timestamp stale terhadap sesi terakhir yang disimpan, overwrite, hash mismatch, dan evaluasi sebelum 17.00 WITA. Operator harus memeriksa kalender dan kelengkapan tanggal (CLI tidak otomatis mendeteksi sesi yang terlewat). Hasil membandingkan model pada semua kandidat yang sama dengan actual high/reference. Tidak menganggap order terisi.
- Minimal 30 sesi prospektif, pertahankan dua model tetap frozen selama fase ini. Promotion gate penelitian mengharuskan lower bound bootstrap session Top3 delta >0, Top10 tidak turun dan Top3 MID/LIQUID tidak turun; rule ditetapkan sebelum evaluasi 29 Des. Ini bukan bukti profit maupun otorisasi eksekusi. Jika tidak lolos, pertahankan V3 baseline.
- `python model_v4.py` tanpa --score-only adalah proses eksperimen/refit, **jangan jalankan selama prospective trial**. Jika refit perlu experiment ID/versi baru, jangan gabungkan dengan cohort forecast sebelumnya.
- Tidak ada daemon, job monitoring tick-by-tick, broker, order otomatis atau jadwal otomatis dibuat.
