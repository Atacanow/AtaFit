# Sonuçlar

`python -m atafit.sonuclar` komutuyla `data/gym_members_exercise_tracking.csv` dosyasından üretildi.
Aynı komut her çalıştırmada aynı sonucu verir (random_state = 42); `tests/test_atafit.py` bunu kontrol eder.

## 1. EDA

- 973 kişi, eksik değer 0, tekrar eden satır 0.
- Sınıflar: 1-Başlangıç 376, 2-Orta 406, 3-İleri 191. İleri azınlıkta (%20), bu yüzden ayrım sınıf oranı korunarak yapıldı ve `class_weight` denendi.
- Seviyeyle en güçlü ilişki: Haftalık gün (+0.84), Yağ oranı (%) (-0.65), Su (L) (+0.30).
- Seans süresi seviyeyi neredeyse tek başına ayırıyor; sitede sorulmadığı ve hedefi sızdırdığı için modele alınmadı ([grafik](eda/sizinti_seans_suresi.png)).

| Grafik | Dosya |
|---|---|
| Sınıf dağılımı | [eda/sinif_dagilimi.png](eda/sinif_dagilimi.png) |
| Seviyeye göre dağılımlar | [eda/dagilimlar.png](eda/dagilimlar.png) |
| Seviyeye göre kutu grafikleri | [eda/seviyeye_gore_ozellikler.png](eda/seviyeye_gore_ozellikler.png) |
| Korelasyon matrisi | [eda/korelasyon.png](eda/korelasyon.png) |
| Cinsiyete göre seviye | [eda/cinsiyet.png](eda/cinsiyet.png) |
| Sayısal özet, aykırı değer sayıları | [eda/eda.json](eda/eda.json) |

![Sınıf dağılımı](eda/sinif_dagilimi.png)
![Dağılımlar](eda/dagilimlar.png)
![Korelasyon](eda/korelasyon.png)

## 2. Model testi

Eğitim 778 kişi, test 195 kişi. Ayarlar yalnızca eğitim bölümünde 5 katlı CV ile seçildi
(C = 1, class_weight = balanced); test bölümü yalnızca bu ölçümde kullanıldı.

| Metrik | Test |
|---|:-:|
| Doğruluk | 0.749 |
| Dengeli doğruluk | 0.794 |
| Macro F1 | 0.791 |
| ROC-AUC (bire karşı hepsi) | 0.933 |
| Log loss | 0.306 |
| Taban model (en sık sınıf) macro F1 | 0.197 |
| Eğitim doğruluğu | 0.843 |
| 5 katlı CV macro F1 (tüm veri) | 0.840 ± 0.017 |

| Sınıf | Kesinlik | Duyarlılık | F1 | Kişi |
|---|:-:|:-:|:-:|:-:|
| Başlangıç | 0.64 | 0.77 | 0.70 | 75 |
| Orta | 0.75 | 0.61 | 0.67 | 82 |
| İleri | 1.00 | 1.00 | 1.00 | 38 |

Karışıklık matrisi (satır gerçek, sütun tahmin; Başlangıç / Orta / İleri):

| | Başlangıç | Orta | İleri |
|---|:-:|:-:|:-:|
| **Başlangıç** | 58 | 17 | 0 |
| **Orta** | 32 | 50 | 0 |
| **İleri** | 0 | 0 | 38 |

**Yorum**
- Macro F1 0.79; her zaman en sık sınıfı tahmin eden baseline 0.20.
- En zor yakalanan sınıf 2-Orta (recall 0.61).
- En sık karışıklık: gerçek 2-Orta → tahmin 1-Başlangıç (32 kişi).
- 5 katlı CV: 0.840 ± 0.017 (kararlı).
- Eğitim doğruluğu 0.84, test doğruluğu 0.75. Fark büyük değil; 5 katlı CV'nin (0.84) test bölümündeki macro F1'den (0.79) yüksek olması, bu test bölümünün ortalamadan biraz zor olduğunu gösteriyor. Belirgin bir aşırı öğrenme yok.

Test bölümündeki her kişinin gerçek seviyesi, tahmini ve sınıf olasılıkları: [model/test_tahminleri.csv](model/test_tahminleri.csv)

![Karışıklık matrisi](model/karisiklik_matrisi.png)
![ROC](model/roc.png)
![Katsayılar](model/katsayilar.png)
