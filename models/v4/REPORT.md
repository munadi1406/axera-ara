# AXERA V4 — Laporan pengujian, 28 Desember 2026
**V4 = challenger penelitian. V3 masih baseline.**
## Hasil paired, 60 hari bursa (29 Sep–21 Des)
Universe identik: 42.740 kandidat, 42.732 label valid, 341 ARA (0,798%).
| Metrik | V3 | V4 |
|---|---:|---:|
| ROC-AUC | 86,46% | 87,24% |
| Average precision | 15,96% | 15,89% |
| Top 1 | 20/60 (33,33%) | 17/60 (28,33%) |
| Top 3 | 48/180 (26,67%) | 47/180 (26,11%) |
| Top 5 | 62/300 (20,67%) | 63/300 (21,00%) |
| Top 10 | 92/600 (15,33%) | 96/600 (16,00%) |
| Hari ≥1 ARA di Top10 | 42/60 | 42/60 |
| Brier (lower better) | 0,007216 | 0,007215 |
Bootstrap paired blok 5 sesi: selisih V4-V3 Top10 +4, interval 95% [-2,+11]; Top3 -1 [-11,+7]. Belum ada bukti peningkatan konsisten. Test ini sudah dilihat pada V2/V3, bukan holdout prospektif.
## Per tier
| Metrik | V3 | V4 |
|---|---:|---:|
| LIQUID Top1 | 7/60 | 9/60 |
| LIQUID Top3 | 21/180 | 21/180 |
| MID Top3 | 31/180 | 37/180 |
| THIN Top3 | 37/180 | 38/180 |
| LIQUID AP | 6,33% | 7,33% |
## Model selection & gate
90 fitur vs 52. Selection block 3 Jul–28 Sep, calibration 31 Mar–sebelum 3 Jul, training sebelumnya. Objective direct 0.273762, blend 0.273499, cascade 0.268632; direct dipilih. Selanjutnya benchmark dilatih dengan data sebelum 3 Jul dan calibration hingga sebelum 29 Sep. Deployment di-refit untuk tanggal as-of 28 Des (training sebelum 2 Okt, calibration 60 sesi terbaru).
Priority gate threshold 5% pada calibration: 42/167 hit. Uji threshold sama: 32/174 (18,39%; Wilson 95% [13,34%,24,81%]), di bawah batas minimum lower 15%. Gate **OFF**. Tidak ada sinyal eksekusi atau claim strategi profit.
## Forecast penelitian 29 Des (20:22 WITA sebelumnya)
V4; GMTD 39,36% dan GOLD 32,74% (THIN), TFCO 9,16% (MID), ALKA 7,64% (LIQUID), BSWD 5,79% (MID). Angka dari model, bukan probabilitas terjamin; 946 inventaris, 698 scored. Seluruh hasil dan pasangan skor V3 dimuat dalam CSV dan ledger.
## Keputusan
Fokus pada 30 sesi paper forecast paired tanpa perubahan model. 10 unit test lulus; checksum forecast baseline V3 cocok. No order book, model Kronos belum diuji, Time Machine masih riset negatif net setelah fee dari V3. Model hanya membantu menentukan apa yang perlu diperiksa, bukan apa yang harus dibeli.
