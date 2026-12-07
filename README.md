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
  &nbsp;·&nbsp; <a href="#ödev-özeti">Ödev özeti</a>
  &nbsp;·&nbsp; <a href="#model">Model</a>
  &nbsp;·&nbsp; <a href="#doğrulama">Doğrulama</a>
</p>

<p align="center">
  <img src="docs/ekran/ana-sayfa.png" alt="AtaFit ana sayfa" width="860">
</p>

## Nasıl çalışıyor

1. **Yedi kısa adım.** Yaş, boy, kilo, haftalık gün, hedef ve istersen kan değerlerin. Bilgilerin yalnızca tarayıcında kalır.
2. **Seviye tahmini.** Üç sınıflı lojistik regresyon Başlangıç, Orta ya da İleri seviyeni hesaplar. Model deneyiminden yüksek bir seviye söylerse program güvenlik için bir kademe hafif tutulur.
3. **Program.** Yeni başlayana haftada 2-3 gün **tüm vücut**, orta seviyeden sonra **İtiş · Çekiş · Bacak** döngüsü (ACSM 2009). Bir seans en fazla 17 çalışma seti; hareketler sinir sistemi yüküne göre sıralanır (önce squat, deadlift, bench gibi ağır çok eklemliler, en son baldır ve karın). Set sayısı, sıra, dinlenme ve hareket seçimi 58 hakemli kaynağa bağlı 12 ölçütle denetlenir.
4. **Takip.** Setlerini kaydedersin; bir sonraki seansta hangi ağırlıkla başlayacağını söyler. 5 haftalık döngü bitince program yenilenir. Bölünmüş programa geçiş için yalnızca gerçekten yaptığın seanslar sayılır.

<p align="center">
  <img src="docs/ekran/seviye.png" alt="Rapordaki seviye tahmini ve modelin olasılıkları" width="860">
</p>

## Örnek: iki kişi, iki program

Aşağıdaki iki profil sitede girilip raporu alındı; sayılar sitenin kendi çıktısıdır.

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
- Tüm vücut antrenmanı ısınmayla 30 dakikaya sığmadığı için seans 45 dakikaya göre kurulur ve raporda nedeni yazar. Program yine 12 ölçütün hepsini geçer.

## Takip ve hareketler

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/takip.png" alt="Takip sayfası"></td>
    <td width="50%"><img src="docs/ekran/form.png" alt="Form sayfasında bench press 3B canlandırması"></td>
  </tr>
  <tr>
    <td align="center"><sub>Takip: seansın hedefleri, kaydettikçe sonraki ağırlık önerisi</sub></td>
    <td align="center"><sub>Form: 36 hareketin 3B canlandırması, doğru yapılış ve sık hatalar</sub></td>
  </tr>
</table>

- Her hareket kartında tekrar aralığı, dinlenme ve "Nasıl yapılır" bağlantısı var.
- Kayıtlar tarayıcıda durur; yedeği indirip başka cihaza yükleyebilirsin.
- Site telefona uygulama gibi yüklenir ve çevrimdışı açılır.

<p align="center">
  <img src="docs/ekran/telefon.png" alt="Telefonda rapor" width="300">
</p>

## Bilim

Programı en çok şekillendiren bulgular makalelerin kendi sayılarıyla gösterilir; yeşil çubuk programın uyguladığı seçenektir. Altında aranabilir bir kaynak kütüphanesi var.

"Soru sor" penceresi önce 35 hazır cevaptan en yakınını arar; hazır cevabı olmayan soruları yapay zekâ (Google Gemini) yalnızca sitedeki kaynaklara dayanarak, kaynak etiketiyle cevaplar. Kullanıcı anahtar girmez: istek, anahtarı gizli tutan küçük bir aracı sunucudan ([`yz-vekil/`](yz-vekil/worker.js), Cloudflare Worker) geçer. İlaç, takviye dozu ya da teşhis soruları yapay zekâya hiç gönderilmez.

<p align="center">
  <img src="docs/ekran/bilim.png" alt="Bilim sayfasında öne çıkan bulgular" width="860">
</p>

## Ödev özeti

| | Ödevde istenen | Projede |
|---|---|---|
| **Görev türü** | Sınıflandırma | Antrenman seviyesi tahmini, 3 sınıf: Başlangıç, Orta, İleri |
| **Yöntem** | Lojistik Regresyon (Logistic Regression) | scikit-learn `LogisticRegression`, çok sınıflı (softmax) · [`atafit/model.py`](atafit/model.py) |
| **1. Veri seti ve önişleme** | | [Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset), 973 satır, 15 sütun; CSV repoda: [`data/gym_members_exercise_tracking.csv`](data/gym_members_exercise_tracking.csv) (Apache 2.0, [kaynak notu](data/KAYNAK.md)). Eksik değer, aralık dışı ve tekrar kontrolü (üçü de 0); sayısallara `StandardScaler`, cinsiyete one-hot; %80 eğitim / %20 test, sınıf oranı korunarak · [`atafit/veri.py`](atafit/veri.py) |
| **2. Model eğitimi** | | 9 özellik (yaş, cinsiyet, kilo, boy, BMI, yağ oranı, dinlenik nabız, haftalık gün, su). Yalnızca eğitim verisinde 5 katlı `GridSearchCV`: C ∈ {0,001 … 100}, `class_weight` ∈ {yok, dengeli}; seçilen C = 1, dengeli. Seans süresi hedefi sızdırdığı için çıkarıldı. |
| **3. EDA** | | Sınıf dağılımı (376 / 406 / 191), dağılımlar, korelasyon, aykırı değer ve sızıntı kontrolü; grafikleri [`sonuclar/eda/`](sonuclar/README.md#1-eda) |
| **4. Değerlendirme ve yorum** | | Ayrılmış 195 kişilik test bölümünde doğruluk, dengeli doğruluk, macro F1, ROC-AUC, log loss, karışıklık matrisi, taban modelle karşılaştırma ve 5 katlı CV; her test kişisinin tahmini [`sonuclar/model/test_tahminleri.csv`](sonuclar/model/test_tahminleri.csv) |

Dört adımın hepsi sitedeki [Model](https://atacanow.github.io/AtaFit/#model) sayfasında grafikleriyle anlatılıyor; ayrıntılı çalışma [`AtaFit.ipynb`](AtaFit.ipynb) defterinde. EDA ve test sonuçlarının tamamı tek komutla yeniden üretilir: [`sonuclar/README.md`](sonuclar/README.md).

### EDA

<table>
  <tr>
    <td width="50%"><img src="sonuclar/eda/sinif_dagilimi.png" alt="Sınıf dağılımı"></td>
    <td width="50%"><img src="sonuclar/eda/sizinti_seans_suresi.png" alt="Seans süresi sızıntı kontrolü"></td>
  </tr>
</table>

<p align="center"><img src="sonuclar/eda/dagilimlar.png" alt="Değişkenlerin seviyeye göre dağılımı" width="860"></p>

- Seviyeyi en çok ayıran değişkenler haftalık antrenman günü (korelasyon +0,84) ve yağ oranı (−0,65).
- Eksik değer ve tekrar eden satır yok. İleri sınıf azınlıkta (%20), bu yüzden ayrım sınıf oranı korunarak yapıldı.
- Seans süresi seviyeyi neredeyse tek başına ayırıyor. Sitede sorulmadığı ve hedefi sızdırdığı için modele alınmadı.

### Sonuçların testi

Model, eğitimde hiç görmediği 195 kişilik test bölümünde ölçüldü. [`tests/test_atafit.py`](tests/test_atafit.py) şunları kontrol ediyor (`test_veri_seti_ve_model_sonuclari`):

- Repodaki CSV gerçek Kaggle verisi: 973 satır, 15 sütun, sınıflar 376 / 406 / 191.
- Sonuçlar yeniden üretildiğinde raporlanan değerlerin birebir aynısı çıkıyor.
- Test kişilerinin hiçbiri eğitim bölümünde yok; tahmin dosyasındaki doğru oranı raporlanan doğrulukla aynı.
- Model taban modelin çok üstünde; eğitim ve test doğruluğu arasında belirgin aşırı öğrenme yok; 5 katlı CV kararlı.
- Sitedeki model (tarayıcıdaki katsayılar) test kişilerine Python'daki modelle aynı olasılıkları veriyor.

<table>
  <tr>
    <td width="50%"><img src="sonuclar/model/karisiklik_matrisi.png" alt="Karışıklık matrisi"></td>
    <td width="50%"><img src="sonuclar/model/roc.png" alt="ROC eğrileri"></td>
  </tr>
</table>

## Model

[Gym Members Exercise Dataset](https://www.kaggle.com/datasets/valakhorasani/gym-members-exercise-dataset) (973 kişi, 15 sütun) ile eğitilen üç sınıflı lojistik regresyon. Test bölümü 195 kişi.

| Macro F1 | Doğruluk | Dengeli doğruluk | ROC-AUC | Log loss | 5 katlı CV (macro F1) | Taban model (macro F1) |
|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| 0,79 | %75 | %79 | 0,93 | 0,31 | 0,84 ± 0,02 | 0,20 |

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/eda.png" alt="Keşifsel veri analizi"></td>
    <td width="50%"><img src="docs/ekran/model.png" alt="Karışıklık matrisi ve sınıf bazında sonuçlar"></td>
  </tr>
  <tr>
    <td align="center"><sub>Keşifsel analiz: seviye dağılımı ve değişken özeti</sub></td>
    <td align="center"><sub>Değerlendirme: karışıklık matrisi, sınıf bazında kesinlik ve duyarlılık</sub></td>
  </tr>
</table>

**Yorum.** Model, her zaman en kalabalık sınıfı söyleyen taban modelin (0,20) çok üstünde (0,79). En zor ayrılan sınıf Orta (duyarlılık 0,61): 82 Orta'nın 32'si Başlangıç tahmin edildi, çünkü bu iki grubun vücut ölçüleri birbirine yakın. İleri sınıf test bölümünde hatasız ayrıldı. CV'nin standart sapması küçük (0,02), yani sonuç tek bir bölmeye bağlı değil. Katsayılarda seviyeyi en çok ayıran değişkenler haftalık antrenman günü (çok gün → İleri) ve yağ oranı (düşük yağ → İleri).

## Doğrulama

Program kuralları 900 simüle kullanıcıyla sınandı; her düzeltmeden sonra test yeniden çalıştırıldı.

- **Program turu:** 12 ölçütün tamamını geçen program %0'dan %94,6'ya çıktı (son tur 17 set tavanıyla; kalan hatalar çoğunlukla 4-6 günlük programlarda yarım setlik baldır ve karın açığı).
- **1 yıllık simülasyon:** 900 kişilik test setiyle 52 hafta antrenman. İlk programların %96,6'sı bütün ölçütleri geçti (ilk tur %79). Takip her döngüde programı yenilediğinde istenen öncelikli bölgelerin hepsi yıl içinde öncelik aldı (sabit programda %80,5).

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/dogrulama.png" alt="Program kalitesi tur tur"></td>
    <td width="50%"><img src="docs/ekran/yillik.png" alt="1 yıllık simülasyon sonuçları"></td>
  </tr>
</table>

## Çalıştırma

```bash
pip install -r requirements.txt
python -m atafit.sonuclar          # EDA grafikleri ve test sonuçları (sonuclar/ klasörü)
python -m pytest -q tests          # testler (sonuçlar, Python ve tarayıcı motoru aynı sonucu veriyor mu)
python -m atafit.web_paketi        # tarayıcı paketini yeniden üret
```

Site `docs/` klasöründen GitHub Pages ile yayınlanır; sunucu olmadan tarayıcıda çalışır.

---

<sub>AtaFit tıbbi teşhis koymaz, ilaç ya da takviye dozu önermez. Kan değerleriyle ilgili sonuçlarını doktorunla değerlendir. Örneklerdeki profiller gösterim içindir, gerçek kişiler değildir.</sub>
