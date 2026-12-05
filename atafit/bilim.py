"""Kanıta dayalı katman: haftalık kas hacmi, beslenme hedefleri ve kaynaklı öneriler.

Programın kendisi (2 çalışma seti, role göre tekrar) kullanıcının antrenman tarzından gelir ve
burada değiştirilmez. Bu modül programı hakemli literatürle karşılaştırır, farkı raporda gösterir
ve her öneriye kaynağını ekler. Tarayıcıdaki docs/yerel.js aynı hesapları birebir yapar.

Tıbbi teşhis koymaz; ilaç ya da takviye dozu önermez.
"""
import math

# ------------------------------------------------------------------ kaynaklar
# ozet: makalenin bulgusunun kendi cümlelerimizle Türkçe özeti
KAYNAKLAR = {
    "schoenfeld2017_hacim": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2017, dergi="Journal of Sports Sciences",
        baslik="Haftalık direnç antrenmanı hacmi ile kas kütlesi artışı arasındaki doz-yanıt ilişkisi (meta-analiz)",
        url="https://doi.org/10.1080/02640414.2016.1210197",
        ozet="15 çalışmanın meta-regresyonu: kas başına haftalık set sayısı arttıkça büyüme kademeli olarak artıyor; "
             "haftada 10 ve üzeri set, daha az sete göre belirgin biçimde daha fazla büyüme sağlıyor."),
    "baz2022_hacim": dict(
        yazar="Baz-Valle ve ark.", yil=2022, dergi="Journal of Human Kinetics",
        baslik="Farklı direnç antrenmanı hacimlerinin kas hipertrofisine etkisi (sistematik derleme)",
        url="https://doi.org/10.2478/hukin-2022-0017",
        ozet="Antrenmanlı genç erkeklerde kas başına haftada 12-20 set makul bir standart; 20 setin üstü "
             "orta hacme göre ek fayda göstermedi."),
    "pelland2026": dict(
        yazar="Pelland, Remmert, Robinson, Hinson, Zourdos", yil=2026, dergi="Sports Medicine (ön baskı: SportRxiv 2024)",
        baslik="Direnç antrenmanında doz-yanıt: haftalık hacim ve frekansın hipertrofi ve kuvvete etkisi (meta-regresyon)",
        url="https://sportrxiv.org/index.php/server/preprint/view/460",
        ozet="Haftalık set sayısı arttıkça büyüme artıyor ama her ek setin katkısı azalıyor. Hacim eşitken frekansın "
             "büyümeye etkisi ihmal edilebilir düzeyde; kuvvette ise frekansın etkisi daha belirgin."),
    "schoenfeld2016_frekans": dict(
        yazar="Schoenfeld, Ogborn, Krieger", yil=2016, dergi="Sports Medicine",
        baslik="Antrenman frekansının kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-016-0543-8",
        ozet="Hacim eşitlendiğinde bir kası haftada 2 kez çalışmak, 1 kez çalışmaktan daha fazla büyüme sağladı; "
             "3 kezin 2 kezden üstün olup olmadığı belirsiz."),
    "schoenfeld2017_yuk": dict(
        yazar="Schoenfeld, Grgic, Ogborn, Krieger", yil=2017, dergi="Journal of Strength and Conditioning Research",
        baslik="Düşük ve yüksek yükle antrenmanda kuvvet ve hipertrofi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0000000000002200",
        ozet="Setler tükenişe yakın yapıldığında hafif ve ağır yük benzer kas büyümesi sağlıyor; "
             "maksimal kuvvet (1RM) ise ağır yükle daha çok artıyor."),
    "refalo2023": dict(
        yazar="Refalo, Helms, Trexler, Hamilton, Fyfe", yil=2023, dergi="Sports Medicine",
        baslik="Tükenişe yakınlığın kas hipertrofisine etkisi (meta-analiz)",
        url="https://doi.org/10.1007/s40279-022-01784-y",
        ozet="Tam tükenişe gitmenin, tükenişe yakın bitirilen setlere göre büyümede anlamlı bir üstünlüğü bulunmadı; "
             "tükenişe yaklaştıkça büyüme artıyor ama ilişki doğrusal değil."),
    "robinson2024": dict(
        yazar="Robinson, Pelland, Remmert ve ark.", yil=2024, dergi="Sports Medicine",
        baslik="Tükenişe kalan tekrar (RIR) ile kuvvet ve hipertrofi arasındaki doz-yanıt (meta-regresyon)",
        url="https://rke.abertay.ac.uk/en/publications/exploring-the-dose-response-relationship-between-estimated-resist/",
        ozet="55 çalışmanın analizi: tükenişe yaklaştıkça kas büyümesi artıyor, kuvvet artışı ise tükenişe "
             "uzaklıktan pek etkilenmiyor."),
    "singer2024": dict(
        yazar="Singer, Wolf, Generoso ve ark.", yil=2024, dergi="Frontiers in Sports and Active Living",
        baslik="Setler arası dinlenme süresinin kas hipertrofisine etkisi (Bayesçi meta-analiz)",
        url="https://doi.org/10.3389/fspor.2024.1429789",
        ozet="60 saniyeden uzun dinlenmenin büyümeye küçük bir faydası olabilir; 90 saniyenin üstünde ek fark görülmedi."),
    "acsm2009": dict(
        yazar="American College of Sports Medicine (Ratamess ve ark.)", yil=2009, dergi="Medicine & Science in Sports & Exercise",
        baslik="Sağlıklı yetişkinlerde direnç antrenmanında ilerleme modelleri (pozisyon bildirgesi)",
        url="https://doi.org/10.1249/MSS.0b013e3181915670",
        ozet="Yeni başlayanlara haftada 2-3 gün, orta seviyeye 3-4 gün, ileri seviyeye 4-5 gün öneriyor; "
             "ağır kuvvet setlerinde en az 3 dk dinlenme tavsiye ediyor."),
    "morton2018": dict(
        yazar="Morton, Murphy, McKellar ve ark.", yil=2018, dergi="British Journal of Sports Medicine",
        baslik="Protein takviyesinin direnç antrenmanıyla kas ve kuvvet kazanımına etkisi (meta-analiz)",
        url="https://doi.org/10.1136/bjsports-2017-097608",
        ozet="49 çalışma, 1863 katılımcı: günlük toplam protein yaklaşık 1,6 g/kg'ı geçtikten sonra yağsız kütle "
             "kazanımına ek katkı görülmedi; güven aralığının üst ucu yaklaşık 2,2 g/kg."),
    "issn2017_protein": dict(
        yazar="Jäger, Kerksick, Campbell ve ark.", yil=2017, dergi="Journal of the International Society of Sports Nutrition",
        baslik="ISSN pozisyon bildirgesi: protein ve egzersiz",
        url="https://doi.org/10.1186/s12970-017-0177-8",
        ozet="Egzersiz yapan çoğu kişi için günde 1,4-2,0 g/kg protein yeterli; kalori açığında antrenmanlı kişiler "
             "kas korumak için 2,3-3,1 g/kg'a ihtiyaç duyabilir. Öğün başına yaklaşık 0,25 g/kg."),
    "helms2014": dict(
        yazar="Helms, Aragon, Fitschen", yil=2014, dergi="Journal of the International Society of Sports Nutrition",
        baslik="Doğal vücut geliştirmede yarışma hazırlığı için kanıta dayalı beslenme önerileri",
        url="https://doi.org/10.1186/1550-2783-11-20",
        ozet="Kası korumak için haftada vücut ağırlığının %0,5-1'i kadar kilo kaybı; yağsız kütlenin kilogramı başına "
             "2,3-3,1 g protein; kalorinin %15-30'u yağdan; günde 3-6 öğün."),
    "iraki2019": dict(
        yazar="Iraki, Fitschen, Espinar, Helms", yil=2019, dergi="Sports",
        baslik="Sezon dışında vücut geliştiriciler için beslenme önerileri",
        url="https://doi.org/10.3390/sports7070154",
        ozet="Kas kazanırken yağ birikimini sınırlamak için %10-20 kalori fazlası ve haftada vücut ağırlığının "
             "%0,25-0,5'i kadar kilo artışı; ileri seviyede daha temkinli bir fazla."),
    "tenhaaf2014": dict(
        yazar="ten Haaf, Weijs", yil=2014, dergi="PLoS One",
        baslik="18-35 yaş rekreasyonel sporcularda dinlenik enerji harcaması tahmini",
        url="https://doi.org/10.1371/journal.pone.0108460",
        ozet="Kilo, boy, yaş ve cinsiyetle çalışan yeni bir denklem geliştirildi; vücut kompozisyonu ölçülemediğinde "
             "spor beslenmesinde bu denklemin kullanılması öneriliyor."),
    "oneill2023": dict(
        yazar="O'Neill ve ark.", yil=2023, dergi="Sports Medicine",
        baslik="Sporcularda dinlenik metabolizma hızı denklemlerinin doğruluğu (meta-analiz)",
        url="https://doi.org/10.1007/s40279-023-01896-z",
        ozet="Karşılaştırılan denklemler içinde ten Haaf denklemi sporcularda en doğru ve en tutarlı sonucu verdi; "
             "katılımcıların yaklaşık %80'ini gerçek değerin ±%10'u içinde tahmin etti."),
    "frankenfield2005": dict(
        yazar="Frankenfield, Roth-Yousey, Compher", yil=2005, dergi="Journal of the American Dietetic Association",
        baslik="Sağlıklı yetişkinlerde dinlenik metabolizma hızı denklemlerinin karşılaştırılması (sistematik derleme)",
        url="https://doi.org/10.1016/j.jada.2005.02.005",
        ozet="Genel nüfusta Mifflin-St Jeor denklemi, ölçülen değerin ±%10'u içinde en çok kişiyi tahmin eden ve "
             "hata aralığı en dar denklem oldu."),
    "wilson2012": dict(
        yazar="Wilson, Marin, Rhea ve ark.", yil=2012, dergi="Journal of Strength and Conditioning Research",
        baslik="Eşzamanlı antrenman: aerobik ve direnç egzersizinin etkileşimi (meta-analiz)",
        url="https://doi.org/10.1519/JSC.0b013e31823a3e2d",
        ozet="Ağırlıkla birlikte yapılan koşu, kuvvet ve kas büyümesini azalttı; bisiklette bu etki görülmedi. "
             "Kardiyonun süresi ve sıklığı arttıkça olumsuz etki büyüdü."),
    "schumann2022": dict(
        yazar="Schumann ve ark.", yil=2022, dergi="Sports Medicine",
        baslik="Eşzamanlı aerobik ve kuvvet antrenmanının uyumu (güncel meta-analiz)",
        url="https://doi.org/10.1007/s40279-021-01587-7",
        ozet="Kardiyo eklemek kas büyümesini ve maksimal kuvveti genel olarak engellemedi; patlayıcı kuvvette, "
             "özellikle aynı seansta yapıldığında, küçük bir azalma görüldü."),
    "bell2023": dict(
        yazar="Bell, Strafford, Coleman, Androulakis Korakakis, Nolan", yil=2023, dergi="Sports Medicine - Open",
        baslik="Kuvvet ve fizik sporlarında deload'u programa yerleştirme (uluslararası Delphi uzlaşısı)",
        url="https://doi.org/10.1186/s40798-023-00633-0",
        ozet="Uzmanlara göre deload genellikle 4-6 haftada bir, yaklaşık 1 hafta yapılır; hacim ve yoğunluk düşürülür."),
    "rogerson2024": dict(
        yazar="Rogerson, Nolan, Androulakis Korakakis ve ark.", yil=2024, dergi="Sports Medicine - Open",
        baslik="Kuvvet ve fizik sporlarında deload uygulamaları (anket, n=246)",
        url="https://doi.org/10.1186/s40798-024-00691-y",
        ozet="Sporcular ortalama 5-6 haftada bir, yaklaşık 6 gün deload yapıyor; setleri ve tekrarları azaltıp "
             "antrenman sıklığını koruyor."),
    "lamon2021": dict(
        yazar="Lamon, Morabito, Arentson-Lantz ve ark.", yil=2021, dergi="Physiological Reports",
        baslik="Tek gecelik uykusuzluğun kas protein sentezine ve hormonlara etkisi",
        url="https://doi.org/10.14814/phy2.14660",
        ozet="Bir gece hiç uyumamak ertesi gün kas protein sentezini yaklaşık %18 düşürdü, kortizolü artırıp "
             "testosteronu azalttı."),
    "potter2022": dict(
        yazar="Potter, Tharion, Holden ve ark.", yil=2022, dergi="Frontiers in Physiology",
        baslik="Çevre ölçüsüne dayalı yağ oranı tahmini: ABD Deniz Piyadeleri araştırması",
        url="https://doi.org/10.3389/fphys.2022.868627",
        ozet="DXA ile karşılaştırıldığında mezura yöntemi erkeklerde yağ oranını ortalama yaklaşık 2,5 puan düşük, "
             "kadınlarda biraz yüksek tahmin etti; sınıflama için yeterli ama araştırma hassasiyetinde değil."),
    "ais_demir": dict(
        yazar="Australian Institute of Sport (Sim ve ark. 2019 çerçevesi)", yil=2022, dergi="AIS Sports Supplement Framework",
        baslik="Sporcularda demir: tarama ve değerlendirme çerçevesi",
        url="https://www.ais.gov.au/__data/assets/pdf_file/0014/1000490/Sport-supplement-fact-sheets-Iron-v4.pdf",
        ozet="Sporcularda ferritin 35 µg/L'nin altı, hemoglobin normal olsa bile anemisiz demir eksikliği olarak "
             "değerlendiriliyor; tanı ve tedavi hekim tarafından yapılmalı."),
}

# ------------------------------------------------------------------ eşikler
HACIM_ESIK = {"alt": 10, "ust": 20}            # kas başına haftalık doğrudan set
HACIM_KAYNAK = ["schoenfeld2017_hacim", "baz2022_hacim", "pelland2026"]
HACIM_BOLGELER = ["göğüs", "sırt", "omuz", "kol", "bacak", "kalça", "baldır", "karın"]

# Haftalık antrenman günü -> fiziksel aktivite katsayısı (TDEE = REE x katsayı, yaklaşık)
AKTIVITE = {2: 1.4, 3: 1.45, 4: 1.55, 5: 1.6, 6: 1.7}
KCAL_KG_YAG = 7700                               # 1 kg vücut ağırlığı değişimi ≈ 7700 kcal (Helms 2014: 3500 kcal/lb)

BESLENME_HEDEF = {
    "yag_yakma":    dict(tur="acik", haftalik=(0.5, 1.0), protein=(2.3, 3.1), protein_taban="yagsiz",
                         kaynak=["helms2014", "issn2017_protein"]),
    "kas_kazanimi": dict(tur="fazla", fazla={1: (10, 20), 2: (10, 20), 3: (5, 10)}, haftalik=(0.25, 0.5),
                         protein=(1.6, 2.2), protein_taban="kilo", kaynak=["iraki2019", "morton2018"]),
    "kuvvet":       dict(tur="idame", protein=(1.6, 2.2), protein_taban="kilo", kaynak=["morton2018", "issn2017_protein"]),
    "genel_saglik": dict(tur="idame", protein=(1.4, 2.0), protein_taban="kilo", kaynak=["issn2017_protein"]),
}
YAG_KALORI_ORAN = (15, 30)                        # Helms 2014


def yuvarla(x, adim=1):
    """Python ve JS'te aynı sonucu veren yarım yukarı yuvarlama."""
    return math.floor(x / adim + 0.5) * adim


def _kg(x):
    return f"{yuvarla(x, 0.05):.2f}".replace(".", ",")


def _erkek(c):
    return str(c).strip().lower().startswith(("e", "m"))


# ------------------------------------------------------------------ hacim
def haftalik_hacim(gunler):
    """gunler: [{"gun", "hareketler": [{"Bölge", "Set"}...]}] -> bölge başına haftalık doğrudan set ve sıklık."""
    setler = {b: 0 for b in HACIM_BOLGELER}
    siklik = {b: 0 for b in HACIM_BOLGELER}
    for g in gunler:
        o_gun = set()
        for h in g["hareketler"]:
            bolge = h["Bölge"].replace(" ⭐", "")
            if bolge in setler:
                setler[bolge] += h["Set"]
                o_gun.add(bolge)
        for b in o_gun:
            siklik[b] += 1
    sonuc = []
    for b in HACIM_BOLGELER:
        s = setler[b]
        if s < HACIM_ESIK["alt"]:
            durum, yorum = "dusuk", (f"Haftada {s} set. Araştırmalarda kas başına 10 setin altı daha az büyümeyle ilişkili; "
                                     f"büyütmek istiyorsan {HACIM_ESIK['alt'] - s} set ekleyebilirsin.")
        elif s <= HACIM_ESIK["ust"]:
            durum, yorum = "uygun", f"Haftada {s} set, araştırmalardaki 10-20 set aralığında."
        else:
            durum, yorum = "yuksek", f"Haftada {s} set. 20 setin üstünde ek faydaya dair kanıt zayıf; toparlanmanı izle."
        sonuc.append({"bolge": b, "set": s, "siklik": siklik[b], "durum": durum, "yorum": yorum})
    return sonuc


# ------------------------------------------------------------------ beslenme
def dinlenik_enerji(cinsiyet, yas, kilo, boy_cm):
    erkek = 1 if _erkek(cinsiyet) else 0
    ten_haaf = 11.936 * kilo + 587.728 * (boy_cm / 100) - 8.129 * yas + 191.027 * erkek + 29.279
    mifflin = 10 * kilo + 6.25 * boy_cm - 5 * yas + (5 if erkek else -161)
    return ten_haaf, mifflin


def beslenme(cinsiyet, yas, kilo, boy_cm, yag_orani, hedef, haftalik_gun, seviye):
    ree, mifflin = dinlenik_enerji(cinsiyet, yas, kilo, boy_cm)
    gun = int(min(max(haftalik_gun, 2), 6))
    katsayi = AKTIVITE[gun]
    idame = ree * katsayi
    h = BESLENME_HEDEF[hedef]

    if h["tur"] == "acik":
        a, b = h["haftalik"]
        alt, ust = idame - kilo * b / 100 * KCAL_KG_YAG / 7, idame - kilo * a / 100 * KCAL_KG_YAG / 7
        degisim = f"Haftada {_kg(kilo * a / 100)}–{_kg(kilo * b / 100)} kg kayıp"
    elif h["tur"] == "fazla":
        fa, fb = h["fazla"][seviye]
        alt, ust = idame * (1 + fa / 100), idame * (1 + fb / 100)
        a, b = h["haftalik"]
        degisim = f"Haftada {_kg(kilo * a / 100)}–{_kg(kilo * b / 100)} kg artış"
    else:
        alt, ust = idame * 0.95, idame * 1.05
        degisim = "Kilonu koru (haftalık ortalaman ±0,2 kg içinde kalsın)"

    taban = kilo * (1 - yag_orani / 100) if h["protein_taban"] == "yagsiz" else kilo
    p_alt, p_ust = h["protein"]
    pr = (yuvarla(taban * p_alt), yuvarla(taban * p_ust))
    orta = (alt + ust) / 2
    yag_g = (yuvarla(orta * YAG_KALORI_ORAN[0] / 100 / 9), yuvarla(orta * YAG_KALORI_ORAN[1] / 100 / 9))
    karb = (yuvarla(max(orta - pr[1] * 4 - yag_g[1] * 9, 0) / 4), yuvarla(max(orta - pr[0] * 4 - yag_g[0] * 9, 0) / 4))
    birim = "yağsız kütlenin kg'ı başına" if h["protein_taban"] == "yagsiz" else "vücut ağırlığının kg'ı başına"
    return {
        "dinlenik": yuvarla(ree, 10), "mifflin": yuvarla(mifflin, 10), "aktivite_katsayisi": katsayi,
        "idame": yuvarla(idame, 10), "kalori": [yuvarla(alt, 10), yuvarla(ust, 10)], "degisim": degisim,
        "protein_g": list(pr), "protein_kural": f"{p_alt:g}–{p_ust:g} g, {birim}",
        "yag_g": list(yag_g), "karbonhidrat_g": list(karb),
        "ogun": f"Günde 3-6 öğün, her öğünde yaklaşık {yuvarla(kilo * 0.4)} g protein (0,4 g/kg)",
        "kaynak": h["kaynak"] + ["tenhaaf2014", "oneill2023"],
        "not": ("Enerji ihtiyacı tahminidir; 2-3 hafta tartılıp haftalık ortalamaya göre kaloriyi 100-200 kcal ayarla. "
                "İdame kalori ten Haaf denklemi ile hesaplandı; genel nüfus denklemi (Mifflin-St Jeor) "
                f"dinlenik enerjiyi {yuvarla(mifflin, 10)} kcal veriyor."),
    }


# ------------------------------------------------------------------ kaynaklı notlar
def kanitlar(p, seviye, hacim, yag_kaynagi, kan_sonuclari=None):
    hedef = p["hedef"]
    k = []
    dinlenme = p.get("dinlenme_sn")
    if dinlenme is not None and dinlenme < 60:
        k.append({"metin": "60 saniyeden kısa dinlenme, kas büyümesinde biraz daha az kazançla ilişkili; "
                           "90 saniyenin üstünde ise fark kalmıyor. Ağır hareketlerde 2-3 dk dinlen.",
                  "kaynak": ["singer2024"]})
    if hedef in ("kas_kazanimi", "yag_yakma", "genel_saglik"):
        k.append({"metin": "Kas büyümesi için ağır ya da hafif yük benzer sonuç verir, yeter ki setler tükenişe "
                           "yakın bitsin. Bu yüzden programda tekrar aralığı hareketin rolüne göre değişiyor.",
                  "kaynak": ["schoenfeld2017_yuk"]})
    else:
        k.append({"metin": "Maksimal kuvvet ağır yükle (düşük tekrar) daha çok artar; temel hareketlerde 3-5 tekrar bu yüzden.",
                  "kaynak": ["schoenfeld2017_yuk", "acsm2009"]})
    k.append({"metin": "Tam tükenişe gitmek, 1-2 tekrar kala bitirmekten daha fazla büyüme sağlamıyor ama daha çok "
                       "yorgunluk biriktiriyor. Tükenişi son sete ya da izole hareketlere sakla.",
              "kaynak": ["refalo2023", "robinson2024"]})
    tek = [h["bolge"] for h in hacim if h["siklik"] == 1 and h["set"] > 0]
    if tek:
        k.append({"metin": f"Haftada tek gün çalışan bölgeler: {', '.join(tek)}. Hacim eşitken frekansın etkisi küçük; "
                           "ama aynı seti iki güne bölmek seans başına yorgunluğu azaltır.",
                  "kaynak": ["schoenfeld2016_frekans", "pelland2026"]})
    if seviye >= 2:
        k.append({"metin": "Her 4-6 haftada bir, yaklaşık 1 haftalık hafif hafta (deload) yap: set ve tekrar sayısını "
                           "azalt, antrenman günlerini koru.",
                  "kaynak": ["bell2023", "rogerson2024"]})
    if hedef == "yag_yakma":
        k.append({"metin": "Kardiyoda bisiklet, yürüyüş veya eliptik seç ve bacak gününden ayrı yap. Koşu ve uzun "
                           "kardiyo kuvvet kazanımını daha çok baltalıyor.",
                  "kaynak": ["wilson2012", "schumann2022"]})
    k.append({"metin": "Uykusuz geçen tek bir gece bile ertesi gün kas protein sentezini düşürüyor. "
                       "Düzenli 7-9 saat uyku programın parçası.",
              "kaynak": ["lamon2021"]})
    if yag_kaynagi.startswith("US Navy"):
        k.append({"metin": "Mezura yöntemi pratik ama yaklaşık ±3-4 puan hata payı taşır. Değişimi izlemek için "
                           "her ay aynı koşullarda ölç; mutlak değeri kesin sayma.",
                  "kaynak": ["potter2022"]})
    if kan_sonuclari:
        for r in kan_sonuclari:
            if r["Test"] == "Ferritin":
                deger = float(str(r["Değer"]).split()[0])
                if deger < 35:
                    k.append({"metin": f"Ferritinin {deger:g} ng/mL. Sporcularda 35'in altı, hemoglobin normal olsa da "
                                       "demir deposu azalması olarak değerlendiriliyor. Bunu doktorunla konuş.",
                              "kaynak": ["ais_demir"]})
    return k


def kaynak_listesi():
    return [{"id": i, **v} for i, v in KAYNAKLAR.items()]
