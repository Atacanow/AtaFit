# EDA: Keşifçi Veri Analizi

Ödevin 2. adımı. Veri: Kaggle "Gym Members Exercise Dataset"
([`data/gym_members_exercise_tracking.csv`](data/gym_members_exercise_tracking.csv), [kaynak notu](data/KAYNAK.md)).
Hedef değişken deneyim seviyesi: Başlangıç, Orta, İleri.

Bu sayfadaki sayılar ve grafikler `python odev.py` ile üretilir
([`odev.py` → `eda`](odev.py#L119-L212)). Ham çıktı [`sonuclar/eda/`](sonuclar/eda/) klasöründe,
sonuçların tamamı [`sonuclar/README.md`](sonuclar/README.md#2-eda) dosyasında.

## Veri seti

- 973 satır, 15 sütun. Veri tipleri: 7 float64, 6 int64, 2 metin (cinsiyet, antrenman türü).
- Eksik değer: 0. Tekrar eden satır: 0.
- Sayısal özet, veri tipleri ve aykırı değer sayıları: [`sonuclar/eda/eda.json`](sonuclar/eda/eda.json).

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

## Bulgular

1. **Sınıflar dengesiz.** Başlangıç 376, Orta 406, İleri 191 kişi; İleri seviye azınlıkta (%19,6). Bu yüzden
   model değerlendirmesinde macro F1 kullanılıyor ve modelde `class_weight` aranıyor.
2. **Seviyeyi en çok iki değişken ayırıyor.** Seviyeyle korelasyon: haftalık antrenman günü +0,84, yağ oranı −0,65,
   su tüketimi +0,30. Yaş, boy, kilo, BMI ve dinlenik nabızla ilişki yok denecek kadar zayıf (|r| < 0,02).
3. **Seviyeye göre ortalamalar.** Haftalık gün: Başlangıç 2,48, Orta 3,53, İleri 4,53. Yağ oranı: 27,63, 27,31,
   14,79. Su: 2,53, 2,48, 3,12 L. Yağ oranı yalnızca İleri seviyede belirgin biçimde düşük; Başlangıç ile Orta'yı
   asıl ayıran haftalık gün sayısı.
4. **Aykırı değerler (IQR).** Kilo 9, BMI 25 değer. Fizyolojik olarak mümkün oldukları için veriden atılmadı.
5. **Veri sızıntısı.** Seans süresi seviyeyi neredeyse tek başına ayırıyor. Modele eklenseydi macro F1 yapay olarak
   0,79'dan 0,90'a çıkıyordu. Bu yükselme gerçek kullanımda yok; bu yüzden seans süresi ve kalori modelden çıkarıldı.

## Grafikler

| # | Grafik | Ne gösteriyor |
|:-:|---|---|
| 1 | [Sınıf dağılımı](sonuclar/eda/sinif_dagilimi.png) | Her seviyede kaç kişi var |
| 2 | [Korelasyon ısı haritası](sonuclar/eda/korelasyon.png) | Sayısal değişkenlerin birbiriyle ve seviyeyle korelasyonu |
| 3 | [Histogramlar](sonuclar/eda/dagilimlar.png) | Her sayısal değişkenin seviyeye göre dağılımı |
| 4 | [Dağılım grafiği](sonuclar/eda/dagilim_grafigi.png) | Haftalık gün ile yağ oranı birlikte seviyeleri ayırıyor |
| 5 | [Kutu grafikleri](sonuclar/eda/seviyeye_gore_ozellikler.png) | Sayısal değişkenlerin seviyeye göre ortanca ve yayılımı |
| 6 | [Cinsiyete göre seviye](sonuclar/eda/cinsiyet.png) | Kadın ve erkeklerde seviye dağılımı |
| 7 | [Sızıntı kontrolü](sonuclar/eda/sizinti_seans_suresi.png) | Seans süresi seviyeyi neredeyse tek başına ayırıyor |

### 1. Sınıf dağılımı
![Sınıf dağılımı](sonuclar/eda/sinif_dagilimi.png)

### 2. Korelasyon ısı haritası
![Korelasyon ısı haritası](sonuclar/eda/korelasyon.png)

### 3. Histogramlar
![Histogramlar](sonuclar/eda/dagilimlar.png)

### 4. Dağılım grafiği
![Dağılım grafiği](sonuclar/eda/dagilim_grafigi.png)

### 5. Kutu grafikleri
![Kutu grafikleri](sonuclar/eda/seviyeye_gore_ozellikler.png)

### 6. Cinsiyete göre seviye
![Cinsiyete göre seviye](sonuclar/eda/cinsiyet.png)

### 7. Sızıntı kontrolü
![Sızıntı kontrolü](sonuclar/eda/sizinti_seans_suresi.png)

## Sonraki adımlar

- Önişleme, model eğitimi ve değerlendirme: [`sonuclar/README.md`](sonuclar/README.md)
- Aynı analizin adım adım açıklamalı hâli: [`AtaFit.ipynb`](AtaFit.ipynb)
