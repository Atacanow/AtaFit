# Sonuçlar

`python odev.py` komutuyla `data/gym_members_exercise_tracking.csv` dosyasından üretildi
(RANDOM_STATE = 42, her çalıştırmada aynı sonuç). Kodu: [`odev.py`](../odev.py).

## 1. Veri seti ve ön işleme

- Kaynak: Kaggle, Gym Members Exercise Dataset ([kaynak notu](../data/KAYNAK.md)). 973 satır, 15 sütun.
- Eksik değer (NaN): 0; tekrar eden satır: 0; aralık dışı: 0. Temizlik sonrası 973 satır.
- BMI, kilo / boy² ile yeniden hesaplandı.
- Kodlama: cinsiyet One-Hot (Gender_Male). Ölçeklendirme: 8 sayısal değişkene StandardScaler. Eksik doldurma: SimpleImputer (sayısalda ortanca, kategorikte en sık değer).
- Hepsi Pipeline içinde, yalnızca eğitim verisiyle öğreniliyor (test verisinden bilgi sızmaz).

## 2. EDA

- Veri tipleri: 7 float64, 6 int64, 2 str.
- Sınıflar: Başlangıç 376, Orta 406, İleri 191. İleri azınlıkta (%20).
- Seviyeyle en güçlü ilişki: Haftalık gün (+0.84), Yağ oranı (%) (-0.65), Su (L) (+0.30).
- Aykırı değer (IQR): Kilo (kg) 9, BMI 25; fizyolojik olarak mümkün oldukları için atılmadı.

| Değişken | Ortalama | Std | En az | Ortanca | En çok |
|---|:-:|:-:|:-:|:-:|:-:|
| Yaş | 38.68 | 12.18 | 18.0 | 40.0 | 59.0 |
| Kilo (kg) | 73.85 | 21.21 | 40.0 | 70.0 | 129.9 |
| Boy (m) | 1.72 | 0.13 | 1.5 | 1.71 | 2.0 |
| BMI | 24.91 | 6.66 | 12.32 | 24.16 | 49.84 |
| Yağ oranı (%) | 24.98 | 6.26 | 10.0 | 26.2 | 35.0 |
| Dinlenik nabız | 62.22 | 7.33 | 50.0 | 62.0 | 74.0 |
| Haftalık gün | 3.32 | 0.91 | 2.0 | 3.0 | 5.0 |
| Su (L) | 2.63 | 0.6 | 1.5 | 2.6 | 3.7 |

| Grafik | Dosya |
|---|---|
| Sınıf dağılımı | [eda/sinif_dagilimi.png](eda/sinif_dagilimi.png) |
| Korelasyon ısı haritası | [eda/korelasyon.png](eda/korelasyon.png) |
| Histogramlar (seviyeye göre) | [eda/dagilimlar.png](eda/dagilimlar.png) |
| Dağılım grafiği (scatter) | [eda/dagilim_grafigi.png](eda/dagilim_grafigi.png) |
| Kutu grafikleri | [eda/seviyeye_gore_ozellikler.png](eda/seviyeye_gore_ozellikler.png) |
| Cinsiyete göre seviye | [eda/cinsiyet.png](eda/cinsiyet.png) |
| Sızıntı kontrolü (seans süresi) | [eda/sizinti_seans_suresi.png](eda/sizinti_seans_suresi.png) |
| Sayısal özet, veri tipleri, aykırı değerler | [eda/eda.json](eda/eda.json) |

![Sınıf dağılımı](eda/sinif_dagilimi.png)
![Korelasyon](eda/korelasyon.png)
![Dağılım grafiği](eda/dagilim_grafigi.png)
![Histogramlar](eda/dagilimlar.png)

## 3. Model eğitimi

- Train/test: %80 / %20, sınıf oranı korunarak (stratify). Eğitim 778, test 195 kişi.
- Model: LogisticRegression, 3 sınıf için multinomial (softmax), max_iter = 5000.
- Hiperparametre: yalnızca eğitim verisinde 5 katlı GridSearchCV, C ∈ {0,001; 0,01; 0,1; 1; 10; 100}, class_weight ∈ {yok, dengeli}. Seçilen C = 1, class_weight = balanced.
- Veri sızıntısı önlendi: ölçekleyici ve kodlayıcı Pipeline içinde yalnızca eğitim verisiyle öğreniyor; test bölümü yalnızca en sonda kullanılıyor; hedefi sızdıran seans süresi ve kalori modele alınmadı. Seans süresi eklenseydi macro F1 0.90 olurdu (yapay yükselme).

## 4. Değerlendirme

| Metrik | Test |
|---|:-:|
| Doğruluk (Accuracy) | 0.749 |
| Dengeli doğruluk | 0.794 |
| Macro F1-Score | 0.791 |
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

Karışıklık matrisi (Confusion Matrix; satır gerçek, sütun tahmin):

| | Başlangıç | Orta | İleri |
|---|:-:|:-:|:-:|
| **Başlangıç** | 58 | 17 | 0 |
| **Orta** | 32 | 50 | 0 |
| **İleri** | 0 | 0 | 38 |

**Yorum**
- Macro F1 0.79; her zaman en kalabalık sınıfı söyleyen taban model 0.20. Model gerçekten öğreniyor.
- Sınıflar dengesiz olduğu için yalnızca doğruluğa (0.75) bakılmadı; dengeli doğruluk 0.79, macro F1 her sınıfa eşit ağırlık veriyor.
- En zor yakalanan sınıf Orta (duyarlılık 0.61). En sık karışıklık: gerçek Orta → tahmin Başlangıç (32 kişi); bu iki grubun vücut ölçüleri birbirine yakın.
- İleri sınıf F1 1.00: düşük yağ oranı ve çok antrenman günüyle net ayrılıyor.
- ROC-AUC 0.93: model sınıfları olasılık olarak iyi sıralıyor; log loss 0.31.
- 5 katlı CV macro F1 0.84 ± 0.02: sonuç tek bir bölmeye bağlı değil.
- Eğitim doğruluğu 0.84, test 0.75: fark büyük değil, belirgin aşırı öğrenme yok.
- Katsayılar: İleri seviyeyi en çok artıran Haftalık gün (+2.00), en çok azaltan Yağ oranı (%) (-3.26).
- Sızıntı testi: seans süresi modele eklenseydi macro F1 0.90 olurdu; bu yapay yükselme gerçek kullanımda yok, bu yüzden sütun modelden çıkarıldı.

Test bölümündeki her kişinin gerçek seviyesi, tahmini ve sınıf olasılıkları: [model/test_tahminleri.csv](model/test_tahminleri.csv)

![Karışıklık matrisi](model/karisiklik_matrisi.png)
![ROC](model/roc.png)
![Katsayılar](model/katsayilar.png)
