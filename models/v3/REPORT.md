# Hasil audit AXERA V3 — 28 Desember 2026

**Layak untuk screening riset, belum layak sebagai sinyal trading mandiri.**

## Cakupan
- 753 hari bursa, model dan kalibrasi dibekukan hingga 21 Desember.
- 946 baris inventaris sesi 28 Desember.
- 698 saham mendapat skor, 248 abstain/WATCH/WAIT.
- LIQUID 320, MID 152, THIN 226; 97 harga rendah yang belum tervalidasi; 42 papan khusus aktif; 107 tidak bertransaksi; 2 status lain.
- Harga minimum baru Rp1 berlaku 28 September 2026: low-price dan special board tidak disamakan dengan model regular >=50.

## Uji historis V3 (60 hari, universe lebih luas)
| Metrik | Hasil |
|---|---:|
| Observasi terverifikasi | 42,732 |
| Kejadian ARA | 341 |
| Base rate | 0.80% |
| ROC-AUC | 86.46% |
| Average precision | 15.96% |
| Top 1 | 20/60 |
| Top 3 | 48/180 |
| Top 5 | 62/300 |
| Top 10 | 92/600 |
| Hari ada minimal satu ARA di Top 10 | 42/60 |
| Top 1 +5% | 44/60 |
| Top 1 +10% | 40/60 |
| Top 1 +15% | 34/60 |

## Perbandingan adil 22.360 baris sama (V2 vs V3)
| Metrik | V2 | V3 |
|---|---:|---:|
| ROC-AUC | 83.93% | 84.35% |
| Top 1 | 10/60 | 7/60 |
| Top 3 | 17/180 | 19/180 |
| Top 5 | 26/300 | 28/300 |
| Top 10 | 40/600 | 37/600 |

Perluasan cakupan membantu hasil broad tetapi bukan bukti model lebih baik pada saham sama. Bootstrap blok 5 sesi: selisih Top 10 −3 hit, interval eksploratif 95% −9 hingga +4. Tidak ada bukti peningkatan yang meyakinkan di universe sama.

## Evaluasi tambahan setelah cutoff
22 Des (diagnostik): V2 melewatkan 4 ARA karena exclude; V3 memasukkan ECII/KDSI/SHID/TRUK namun tidak ada dalam Top 10 (rank 61/411/23/16). 
23 dan 28 Des (retrospektif): 4/20 kandidat Top 10 menyentuh ARA, 4/5 kejadian ARA yang terverifikasi tertangkap. Hanya dua hari, bukan estimasi win rate; data ini telah ditinjau selama pengembangan.
Forecast berikutnya dicatat sebelum sesi 29 Des; perlu diuji prospektif.

## Intraday / Time Machine
- 313 saham, 59 sesi; 20 sesi uji. Kandidat Top 3: 60 pilihan, 25 fill terverifikasi, 19 tidak fill, 16 tidak terverifikasi.
- 5/25 target tercapai, 5/25 hasil bersih positif; rata-rata bersih -1.66% per fill setelah biaya 0,40% dan satu tick tiap sisi.
- Tidak ada threshold lolos periode kalibrasi: mode ABSTAIN. Model post-opening ARA eksploratif Top 3: 6/60. Tidak menjamin entry.
- Kronos adapter tersedia, belum dijalankan bobotnya. Order book belum terintegrasi karena sumber historis tidak ada.

## Putusan 
V3 dipromosikan sebagai perluasan screener research dan paper forecast, bukan sistem eksekusi. V2 tetap benchmark universe likuid. Gunakan skor hanya untuk shortlist dan validasi candle/volume, risiko likuiditas, referensi harga dan antrean. 
