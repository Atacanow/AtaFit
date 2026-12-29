<p align="center">
  <img src="docs/ikon/ikon.svg" width="72" alt="AtaFit">
</p>

<h1 align="center">AtaFit</h1>

<p align="center">
  <b>Kanıta dayalı antrenman asistanı.</b><br>
  Seviyeni tahmin eder, sana özel programını çıkarır, setlerini takip eder ve her önerisini hakemli bir araştırmaya dayandırır.
</p>

<p align="center">
  <a href="https://atacanow.github.io/AtaFit/"><b>Siteyi aç →</b></a>
  &nbsp;·&nbsp; <a href="#örnek-iki-kişi-iki-program">Örnekler</a>
  &nbsp;·&nbsp; <a href="#ödev-lojistik-regresyon-ile-sınıflandırma">Ödev</a>
  &nbsp;·&nbsp; <a href="#doğrulama">Doğrulama</a>
</p>

<p align="center">
  <img src="docs/ekran/ana-sayfa.png" alt="AtaFit ana sayfa" width="860">
</p>

## Ödev: Lojistik Regresyon ile Sınıflandırma

| | |
|---|---|
| **Öğrenci** | Atacan Aydın |
| **Problem türü** | Sınıflandırma: spor salonu üyesinin antrenman seviyesi (1 Başlangıç, 2 Orta, 3 İleri) |
| **Algoritma** | Lojistik Regresyon (Logistic Regression), çok sınıflı (multinomial / softmax), scikit-learn |
| **Veri seti** | [Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset) (Kaggle), 973 satır, 15 sütun · [`data/gym_members_exercise_tracking.csv`](data/gym_members_exercise_tracking.csv) |
| **Çalıştırılabilir kod** | [`odev.py`](odev.py): dört adımın hepsi tek dosyada, adım adım çıktı verir |
| **Sonuçlar** | [`sonuclar/README.md`](sonuclar/README.md): bütün tablolar, grafikler ve yorumlar |
| **Projenin amacı** | Kullanıcının cihazsız bilebileceği 9 bilgiden (yaş, cinsiyet, kilo, boy, BMI, yağ oranı, dinlenik nabız, haftalık gün, su) seviyesini tahmin edip ona uygun antrenman programını kurmak. Model aşağıdaki sitede canlı çalışıyor. |

```bash
pip install -r requirements-dev.txt   # uygulama + test paketleri (sürümler sabit)
python odev.py            # 1-4. adımlar; grafikler, metrikler ve rapor sonuclar/ klasörüne yazılır
python -m pytest -q tests # sonuçların testi dahil bütün testler
```

### Değerlendirme ölçütleri: projede nerede?

| # | Ölçüt | Projede yapılan | Nerede |
|:-:|---|---|---|
| 1 | **Veri seti seçimi ve ön işleme** | Kaggle'dan özgün veri seti (Apache 2.0). Eksik değer (NaN) kontrolü ve temizliği (`dropna` + `SimpleImputer`; bu veride eksik değer çıkmadı), BMI tutarlılık kontrolü, aralık dışı ve tekrar eden satır kontrolü. Kategorik veri kodlama: cinsiyete **One-Hot Encoding**. Ölçeklendirme: 8 sayısal değişkene **StandardScaler**. | Kod: [`odev.py` → `veri_ve_on_isleme`](https://github.com/Atacanow/AtaFit/blob/main/odev.py#L78-L118) ve [`pipeline_kur`](https://github.com/Atacanow/AtaFit/blob/main/odev.py#L213-L252)<br>Defter: [`AtaFit.ipynb`](AtaFit.ipynb) § 1 ve § 3<br>Veri: [`data/`](data/) · [kaynak notu](data/KAYNAK.md)<br>Sonuç: [`sonuclar/README.md` § 1](sonuclar/README.md#1-veri-seti-ve-ön-işleme) |
| 2 | **Keşifçi veri analizi (EDA) ve görselleştirme** | Boyut (973 × 15), veri tipleri, özet istatistikler, sınıf dağılımı, IQR ile aykırı değerler. 7 grafik: **korelasyon ısı haritası, histogramlar, dağılım grafiği (scatter)**, kutu grafikleri, sınıf dağılımı, cinsiyete göre seviye, sızıntı kontrolü. | Kod: [`odev.py` → `eda`](https://github.com/Atacanow/AtaFit/blob/main/odev.py#L119-L212)<br>Yorumlu anlatım: [`EDA.md`](EDA.md)<br>Defter: [`AtaFit.ipynb`](AtaFit.ipynb) § 2<br>Grafikler: [`sonuclar/eda/`](sonuclar/eda/)<br>Sonuç: [`sonuclar/README.md` § 2](sonuclar/README.md#2-eda) |
| 3 | **Model eğitimi ve doğru uygulama** | **Train/test ayrımı** %80 / %20, sınıf oranı korunarak (778 / 195). **Veri sızıntısı önlendi**: ölçekleyici ve kodlayıcı Pipeline içinde yalnızca eğitim verisiyle öğreniyor; hiperparametre araması yalnızca eğitim verisinde (5 katlı GridSearchCV); test bölümü yalnızca en sonda kullanılıyor; hedefi sızdıran seans süresi ve kalori modelden çıkarıldı (eklenseydi macro F1 yapay olarak 0,79'dan 0,90'a çıkıyordu). Sınıflandırmaya uygun parametreler: multinomial, `C` ve `class_weight` araması, `max_iter=5000`. | Kod: [`odev.py` → `pipeline_kur`, `model_egitimi`](https://github.com/Atacanow/AtaFit/blob/main/odev.py#L213-L252)<br>Defter: [`AtaFit.ipynb`](AtaFit.ipynb) § 4<br>Sonuç: [`sonuclar/README.md` § 3](sonuclar/README.md#3-model-eğitimi) |
| 4 | **Model değerlendirme ve metrik yorumlama** | Test bölümünde **Accuracy** 0,75, **macro F1-Score** 0,79, dengeli doğruluk 0,79, ROC-AUC 0,93, log loss 0,31, **Confusion Matrix**, sınıf bazında kesinlik/duyarlılık, taban modelle karşılaştırma (0,20) ve 5 katlı CV (0,84 ± 0,02). Her metriğin kısa yorumu. | Kod: [`odev.py` → `degerlendirme`](https://github.com/Atacanow/AtaFit/blob/main/odev.py#L253-L350)<br>Defter: [`AtaFit.ipynb`](AtaFit.ipynb) § 5<br>Grafikler: [`sonuclar/model/`](sonuclar/model/)<br>Sonuç: [`sonuclar/README.md` § 4](sonuclar/README.md#4-değerlendirme)<br>Test tahminleri: [`test_tahminleri.csv`](sonuclar/model/test_tahminleri.csv) |
| 5 | **GitHub teslimi ve kod düzeni** | Veri seti, çalıştırılabilir kod (`.py` ve `.ipynb`) ve sonuçlar repoda. Bu README projenin amacını, veri kaynağını ve sonuçları açıklıyor. Sonuçların testi: aynı komut her çalıştırmada aynı sonucu veriyor ve test bunu kontrol ediyor. | [`odev.py`](odev.py) · [`AtaFit.ipynb`](AtaFit.ipynb) · [`data/`](data/) · [`sonuclar/`](sonuclar/) · [`tests/test_atafit.py`](tests/test_atafit.py) (`test_veri_seti_ve_model_sonuclari`) |

### Sonuçlar

| Doğruluk | Macro F1 | Dengeli doğruluk | ROC-AUC | Log loss | 5 katlı CV (macro F1) | Taban model (macro F1) |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 0,75 | 0,79 | 0,79 | 0,93 | 0,31 | 0,84 ± 0,02 | 0,20 |

<table>
  <tr>
    <td width="50%"><img src="sonuclar/eda/korelasyon.png" alt="Korelasyon ısı haritası"></td>
    <td width="50%"><img src="sonuclar/eda/dagilim_grafigi.png" alt="Dağılım grafiği"></td>
  </tr>
  <tr>
    <td width="50%"><img src="sonuclar/model/karisiklik_matrisi.png" alt="Karışıklık matrisi"></td>
    <td width="50%"><img src="sonuclar/model/roc.png" alt="ROC eğrileri"></td>
  </tr>
</table>

**Yorum.**
- Model, her zaman en kalabalık sınıfı söyleyen taban modelin (macro F1 0,20) çok üstünde (0,79).
- En zor ayrılan sınıf Orta (duyarlılık 0,61): 82 Orta'nın 32'si Başlangıç tahmin edildi, çünkü bu iki grubun vücut ölçüleri birbirine yakın.
- İleri sınıf test bölümünde hatasız ayrıldı: düşük yağ oranı ve çok antrenman günüyle net ayrılıyor.
- CV'nin standart sapması küçük (0,02), yani sonuç tek bir bölmeye bağlı değil. Eğitim doğruluğu 0,84, test 0,75: belirgin aşırı öğrenme yok.
- Sınırlılık: sınıflar arasındaki sınırlar gerçek hayatta beklenmeyecek kadar keskin, yani veri büyük ihtimalle sentetik. İleri sınıfın hatasız ayrılması buna bağlı olabilir; gerçek kullanıcılarda başarı daha düşük çıkabilir.
- Seviyeyi en çok ayıran değişkenler haftalık antrenman günü (korelasyon +0,84) ve yağ oranı (−0,65).

**Sonuçların testi.** [`tests/test_atafit.py`](tests/test_atafit.py) içindeki `test_veri_seti_ve_model_sonuclari` şunları kontrol ediyor:
- repodaki CSV gerçek Kaggle verisi mi (973 satır, 15 sütun, sınıflar 376 / 406 / 191);
- `odev.py` yeniden çalıştırıldığında raporlanan sonuçların birebir aynısı çıkıyor mu;
- test kişilerinden hiçbiri eğitimde kullanılmış mı;
- sitede çalışan model test kişilerine aynı olasılıkları veriyor mu.

**Defter: [`AtaFit.ipynb`](AtaFit.ipynb).** Aynı çalışmanın adım adım açıklamalı hâli (Colab'da çalışır). Asistan modeli `odev.py` ile aynı 9 özelliği kullanır ve aynı sonucu verir; seans süresinin eklendiği sızıntı testi (macro F1 0,90) de defterde karşılaştırma olarak duruyor.

---

## Uygulama: AtaFit sitesi

Model, sitede kişiye özel antrenman programı kuran bir asistanın parçası olarak çalışıyor.

## Nasıl çalışıyor

1. **Yedi kısa adım.** Yaş, boy, kilo, haftalık gün, hedef ve istersen kan değerlerin. Bilgilerin yalnızca tarayıcında kalır.
2. **Seviye tahmini.** Üç sınıflı lojistik regresyon Başlangıç, Orta ya da İleri seviyeni hesaplar. Model deneyiminden yüksek bir seviye söylerse program güvenlik için bir kademe hafif tutulur.
3. **Program.** Yeni başlayana haftada 2-3 gün **tüm vücut**, orta seviyeden sonra **İtiş · Çekiş · Bacak** döngüsü (ACSM 2009). Orta ve ileri seviyede bir seans en fazla 17, yeni başlayanda en fazla 22 çalışma seti; hareketler sinir sistemi yüküne göre sıralanır (önce squat, deadlift, bench gibi ağır çok eklemliler, en son baldır ve karın). Set sayısı, sıra, dinlenme ve hareket seçimi kaynaklara dayanan 13 ölçütle denetlenir.
4. **Takip.** Setlerini kaydedersin; bir sonraki seansta hangi ağırlıkla başlayacağını söyler. 5 haftalık döngü bitince program yenilenir. Bölünmüş programa geçiş için yalnızca gerçekten yaptığın seanslar sayılır.

<p align="center">
  <img src="docs/ekran/seviye.png" alt="Rapordaki seviye tahmini ve modelin olasılıkları" width="860">
</p>

## Örnek: iki kişi, iki program

Aşağıdaki iki profil sitede girilip raporu alındı; sayılar ve görüntüler sitenin 7 Aralık 2026 sürümünün çıktısıdır. O sürüm 12 ölçütle denetliyordu; program kuralları sonra güncellendi, bugün aynı profille farklı set sayıları çıkar.

| | Yeni başlayan | Orta seviye |
|---|---|---|
| **Profil** | Kadın, 21 yaş, 165 cm, 62 kg, yaklaşık 4 aydır spor yapıyor | Erkek, 27 yaş, 178 cm, 80 kg, 2 yıldır spor yapıyor |
| **İstek** | Kas kazanımı, haftada 3 gün, seans en fazla 60 dk | Kas kazanımı, haftada 4 gün, en fazla 75 dk, öncelik göğüs |
| **Model** | Başlangıç (%58) | İleri (%80) → deneyimi 3 yıldan az olduğu için **Orta** |
| **Program** | Tüm vücut, haftada 3 seans: 9 hareket, 17 set, ~55 dk | İtiş · Çekiş · Bacak, haftada 4 seans: 17 / 17 / 17 set, 50 / 45 / 45 dk |
| **Denetim** | 12 ölçütün 12'si geçti | 12 ölçütün 12'si geçti |

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/program-baslangic.png" alt="Yeni başlayan için tüm vücut programı"></td>
    <td width="50%"><img src="docs/ekran/program-orta.png" alt="Orta seviye için İtiş Çekiş Bacak programı"></td>
  </tr>
  <tr>
    <td align="center"><sub>Yeni başlayan: her seans aynı tüm vücut antrenmanı</sub></td>
    <td align="center"><sub>Orta seviye: günler sırayla, göğüs öncelikli (fazladan set)</sub></td>
  </tr>
</table>

**Kişisel sınırlar da hesaba katılır.** Aynı yeni başlayan seans süresi olarak 30 dakika seçip romanian deadlift yapamadığını işaretlerse:

- RDL'nin yerine aynı kalça menteşesi kalıbında **back extension**, arka bacak için de **oturarak leg curl** gelir.
- Tüm vücut antrenmanı ısınmayla 30 dakikaya sığmadığı için seans 45 dakikaya göre kurulur ve raporda nedeni yazar. O sürümde program yine 12 ölçütün hepsini geçti.

## Takip ve hareketler

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/takip.png" alt="Takip sayfası"></td>
    <td width="50%"><img src="docs/ekran/form.png" alt="Form sayfasında lat pulldown 3B canlandırması: çalışan sırt kasları kırmızı"></td>
  </tr>
  <tr>
    <td align="center"><sub>Takip: seansın hedefleri, kaydettikçe sonraki ağırlık önerisi</sub></td>
    <td align="center"><sub>Form: 39 hareketin 3B canlandırması, çalışan kaslar, doğru yapılış ve sık hatalar</sub></td>
  </tr>
</table>

- Her hareket kartında tekrar aralığı, dinlenme ve "Nasıl yapılır" bağlantısı var.
- Kayıtlar tarayıcıda durur; yedeği indirip başka cihaza yükleyebilirsin.
- Site telefona uygulama gibi yüklenir ve çevrimdışı açılır.

<p align="center">
  <img src="docs/ekran/telefon.png" alt="Telefonda rapor" width="300">
</p>

## Bilim

Programı en çok şekillendiren bulgular makalelerin kendi sayılarıyla gösterilir; yeşil çubuk programın uyguladığı seçenektir. Altında 82 makale ve kılavuzluk, aranabilir bir kaynak kütüphanesi var.

"Soru sor" penceresi önce 35 hazır cevaptan en yakınını arar; hazır cevabı olmayan soruları yapay zekâ (Google Gemini) yalnızca sitedeki kaynaklara dayanarak, kaynak etiketiyle cevaplar. Kullanıcı anahtar girmez: istek, anahtarı gizli tutan küçük bir aracı sunucudan ([`yz-vekil/`](yz-vekil/worker.js), Cloudflare Worker) geçer. İlaç, takviye dozu ya da teşhis soruları yapay zekâya hiç gönderilmez.

<p align="center">
  <img src="docs/ekran/bilim.png" alt="Bilim sayfasında öne çıkan bulgular" width="860">
</p>

## Doğrulama

Program kuralları 900 simüle kullanıcıyla sınandı; her düzeltmeden sonra test yeniden çalıştırıldı.

- **Program turu:** Ölçütlerin tamamını geçen program %0'dan %96,3'e çıktı (son tur, 13 ölçüt; süre ve hedef seçimi de deneniyor). En zor seçenek 30 dakikalık seans: orta ve ileri seviyede bu sürede geçme oranı %75.
- **1 yıllık simülasyon:** 900 kişilik test setiyle 52 hafta antrenman. İlk programların %98,9'u bütün ölçütleri geçti (ilk tur %79). Takip her döngüde programı yenilediğinde istenen öncelikli bölgelerin hepsi yıl içinde öncelik aldı (sabit programda %80,5).

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/dogrulama.png" alt="Program kalitesi tur tur"></td>
    <td width="50%"><img src="docs/ekran/yillik.png" alt="1 yıllık simülasyon sonuçları"></td>
  </tr>
</table>

<sub>Görüntüler 7 Aralık 2026 sürümünden; güncel grafikler sitenin Doğrulama sayfasında.</sub>

## Çalıştırma

```bash
pip install -r requirements-dev.txt   # uygulama + test paketleri (sürümler sabit)
python odev.py                     # ödev: EDA grafikleri, model ve test sonuçları (sonuclar/ klasörü)
python -m pytest -q tests          # testler (sonuçlar, Python ve tarayıcı motoru aynı sonucu veriyor mu)
python -m atafit.web_paketi        # tarayıcı paketini yeniden üret
```

Site `docs/` klasöründen GitHub Pages ile yayınlanır; sunucu olmadan tarayıcıda çalışır.

---

<sub>AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleriyle ilgili sonuçlarını doktorunla değerlendir. Örneklerdeki profiller gösterim içindir, gerçek kişiler değildir.</sub>
