"""Hareket gösterimi: programdaki hareketlerin 3B animasyonları, ipuçları ve sık yapılan hatalar.

Bu bir öğretici gösterimdir; kullanıcının kendi formunu değerlendirmez. Tıbbi teşhis koymaz.

Pozlar atafit/poz3d.py içindedir (gerçek oranlı insan modeli, başlangıç ve bitiş). Tarayıcı docs/hareket3d.js ile
oynatır; tests/test_atafit.py her pozun fiziksel olarak mümkün olduğunu ve deadlift/squat'ta barın orta ayağın
üstünde kaldığını denetler.
İpucu satırları [metin, [kaynak kimlikleri]]; kaynağı olmayan ipuçları genel antrenman tekniğidir.
"""
from . import program
from .poz3d import POZ3D

UYARI = ("Bu bir hareket gösterimidir; senin formunu değerlendirmez. Ağrı hissedersen ya da hareketten emin değilsen "
         "bir antrenörden destek al. Animasyonun hızı gösterim içindir, antrenman temposu değildir.")
KAYNAKSIZ_NOT = "Kaynağı yazılmayan ipuçları genel antrenman tekniğidir; tek tek hakemli çalışmaya dayanmaz."


def _h(ipucu=(), hata=()):
    return dict(ipucu=[list(i) for i in ipucu], hata=list(hata))


ROM = ("Hareketi tam açıklıkta yap: en alçak noktaya kadar in, en üstte tam aç.", ["wolf2023", "schoenfeld_grgic2020"])

FORM = {}

# ------------------------------------------------------------------ göğüs
FORM["bench"] = _h(
    ipucu=[("Kürek kemiklerini geri ve aşağı sık, bankta sabit tut; omuzların öne yuvarlanmasın.", []),
           ("Tutuşunu omuz genişliğinin yaklaşık 1,5 katını geçirmeden seç; daha dar tutuş ve geri çekilmiş kürek kemikleri omuz yükünü azalttı.", ["green2007", "noteboom2024"]),
           ("Barı kontrollü indir, göğsün alt kısmına değdir ve omuzlarına doğru hafif çapraz bir yolla it; deneyimli kaldırıcılar barı daha yavaş indirip omza yakın bir yol izliyor.", ["madsen1984"]),
           ROM],
    hata=["Barı göğüste zıplatmak: bar göğse dokunup kontrollü geri dönmeli.",
          "Kalçayı bankdan kaldırmak: ayakların yerde, kalçan bankta kalsın."])

FORM["incline"] = _h(
    ipucu=[("Bank eğimini orta tut (yaklaşık 30-45°); çok dik olursa iş omuza kayar.", []),
           ("Bar üst göğse insin; omuz kuşağını geri ve aşağı sabit tut.", []),
           ROM],
    hata=["Başı bankdan kaldırıp boynu öne uzatmak.",
          "Barı boyna doğru indirmek."])

FORM["incline_db"] = _h(
    ipucu=[("Dambılları omuz hizasında başlat, üst göğse doğru birbirine yaklaşarak it.", []),
           ("Aşağıda dirsekler gövdenin biraz gerisinde kalsın; dambıllar omuz çizgisinin altına düşmesin.", []),
           ROM],
    hata=["Başı bankdan kaldırıp boynu öne uzatmak.",
          "Barı boyna doğru indirmek."])

FORM["fly"] = _h(
    ipucu=[("Dirsekleri hafif bükülü sabit tut; hareket omuzdan gelsin, dirsek bükülüp açılmasın.", []),
           ("Dambıllar göğüs hizasına inince dur; daha aşağı inmek omuz önünü fazla zorlar.", []),
           ("Yukarı çıkarken dambılları kucaklar gibi birbirine yaklaştır.", [])],
    hata=["Hareketi press'e çevirmek: dirsekleri büküp yük kaldırmak.",
          "Dambılları omuz hizasının altına düşürmek."])

FORM["dips"] = _h(
    ipucu=[("Göğüs için gövdeni hafif öne eğ, dirsekler hafif yana açılsın.", []),
           ("Omuzların dirseklerin biraz üstüne gelene kadar in; daha derine inme.", []),
           ("Omuzlarını kulaklarından uzak tut, sıkıştırma.", [])],
    hata=["Omuzları kulağa doğru yükseltmek.",
          "Çok derine inip omuz önünde gerilme hissetmek: ağrı varsa dur."])

FORM["pec_deck"] = _h(
    ipucu=[("Koltuğu, tutamaklar omuz hizasının biraz altında kalacak yüksekliğe ayarla; sırtın minderde kalsın.", []),
           ("Dirsekleri hafif bükülü sabit tut; kolları kucaklar gibi göğsünün önünde birleştir, hareket omuzdan gelsin.", []),
           ("Geri açarken göğüste gerilmeyi hissedene kadar git, kolların omuz çizgisinin gerisine kaçmasın; yükü kontrollü bırak.", [])],
    hata=["Ağırlığı geri dönüşte bırakıp makinenin çarpmasına izin vermek.",
          "Omuzları öne yuvarlayıp göğsü minderden ayırmak.",
          "Dirsekleri büküp açarak hareketi press'e çevirmek."])

# ------------------------------------------------------------------ omuz
FORM["military"] = _h(
    ipucu=[("Bar çene hizasında başlar; çenen geri giderek barın yolunu açar.", []),
           ("Kalçanı ve kaslarını sık, belini aşırı kavisletme; kaburgalar aşağıda kalsın.", []),
           ("Bar tepede kulakların hizasında, gövdenin tam üstünde kilitlenir.", [])],
    hata=["Belini geriye yaylandırıp bu hareketi göğüs presine çevirmek.",
          "Bacaklarla itip barı sallamak."])

FORM["omuz_press"] = _h(
    ipucu=[("Sırtını minderde tut; bar yüz hizasında başlar, alnının önünden geçer.", []),
           ("Dirsekler barın hafif önünde kalsın; tam kilitlemeden önce dur.", []),
           ROM],
    hata=["Sırtı minderden ayırıp belini kavisletmek.",
          "Barı aşağıda çok alçaltmak ve omuzu zorlamak."])

FORM["lateral"] = _h(
    ipucu=[("Dirsekler hafif bükülü; dambılları yana ve hafif öne doğru, omuz hizasına kadar kaldır.", []),
           ("Dambılın küçük parmak tarafı hafif yukarıda olsun; sallanmadan, gövdeyi sabit tut.", []),
           ("İnerken kontrolü kaybetme; yükü bırakıp düşürme.", [])],
    hata=["Omuzları kulağa çekip yükselterek kaldırmak (trapez devreye girer).",
          "Gövdeyi sallayarak ivme almak."])

FORM["delt_fly"] = _h(
    ipucu=[("Kalçadan öne eğil, sırtını düz tut; dambıllar omuzların altından başlasın.", []),
           ("Kolları dirsekler hafif bükülü olarak yana aç, kürek kemiklerini çok sıkma.", []),
           ("Üstte durup yükü kontrollü indir.", [])],
    hata=["Gövdeyi kaldırıp sallanarak ivme almak.",
          "Kolları çok yukarı çıkarıp sırt ortasını çalıştırmak."])

FORM["ters_pec_deck"] = _h(
    ipucu=[("Makineye dönük otur, göğsünü pede daya; tutamaklar omuz hizasında olsun.", []),
           ("Kolları dirsekler hafif bükülü olarak yana aç; eller gövde çizgisine gelince dur.", []),
           ("Omuzlarını kulaklardan uzak tut, yükü kontrollü geri götür.", [])],
    hata=["Göğsü pedden kaldırıp gövdeyle ivme almak.",
          "Omuzları kulağa çekip trapezle kaldırmak.",
          "Kürek kemiklerini çok sıkıp hareketi sırt ortasına kaydırmak."])

# ------------------------------------------------------------------ sırt
FORM["deadlift"] = _h(
    ipucu=[("Bar ayağın ortasının üstünde başlar, kaval kemiğine yakın kalır; göğüs açık, omurga nötr.", ["edington2018"]),
           ("Barı çekmeden önce kollarını gergin al; yükü bacaklarla yerden ittirerek kaldır.", []),
           ("Tepede kalçanı öne sık, belini geriye yaylandırma.", [])],
    hata=["Belini yuvarlamak: omurga çok bükülürse dur, yükü azalt.",
          "Barı vücuttan uzaklaştırmak."])

FORM["barfiks"] = _h(
    ipucu=[("Çubuğu omuz genişliğinde, avuç içi sana dönük (chin-up) tut; omuzlar kulağından uzak.", []),
           ("Çekişi dirseklerini aşağı ve gövdeye doğru sürerek yap.", []),
           ("Aşağıda kolları tam açıp kontrollü in.", [])],
    hata=["Bacaklarla sallanarak ivme almak.",
          "Yarım tekrar: aşağıda kolları açmamak."])

FORM["lat"] = _h(
    ipucu=[("Hafif geriye yaslan, göğsünü yukarı aç; barı üst göğse doğru çek.", []),
           ("Çekişi dirseklerini aşağı ve yana sürerek yap, omuzları kulaklardan uzak tut.", []),
           ("Yukarı çıkarken kollarını tam aç, ama omuzların yukarı çekilmesine izin verme.", [])],
    hata=["Gövdeyle öne arkaya sallanmak.",
          "Barı ensenin arkasına çekmek."])

FORM["lat_dar"] = _h(
    ipucu=[("Dar tutamağı (V-bar) göğse yakın çek; dirsekler gövdenin yanından geçsin.", []),
           ("Hafif geriye yaslan, göğüs yukarıda kalsın.", []),
           ("Yukarıda kolları tam aç, kontrollü bırak.", [])],
    hata=["Gövdeyle öne arkaya sallanmak.",
          "Barı ensenin arkasına çekmek."])

FORM["row"] = _h(
    ipucu=[("Kalçadan öne eğil, sırt düz; bar dizlerinin altında asılı başlar.", []),
           ("Barı alt göğüs ya da karın hizasına dirsekleri arkaya sürerek çek.", []),
           ("Gövde açını koru; tekrar boyunca belin sabit kalsın.", [])],
    hata=["Her tekrarda gövdeyi yukarı kaldırıp ivme almak.",
          "Sırtı yuvarlamak."])

FORM["kablo_row"] = _h(
    ipucu=[("Gövdeni dik tut; çekerken omuzlarını geri ve aşağı sık.", []),
           ("Tutamağı karnına doğru çek, dirsekler gövdenin yanından geçsin.", []),
           ("Öne uzanırken sırtını yuvarlama.", [])],
    hata=["Çekerken geriye yatmak.",
          "Omuzları kulağa çekmek."])

# ------------------------------------------------------------------ kol
FORM["barbell_curl"] = _h(
    ipucu=[("Dirsekler gövdenin yanında sabit; yalnızca ön kol hareket etsin.", []),
           ("Yukarıda kasa kısaca odaklan, aşağıda kolu tam aç.", ["wolf2023"]),
           ("Gövdeni dik tut, yükü sallamadan kaldır.", [])],
    hata=["Gövdeyi geriye yaslayıp kaldırmak.",
          "Dirsekleri öne atmak: iş omuza kayar."])

FORM["hammer"] = _h(
    ipucu=[("Avuç içleri birbirine dönük (çekiç tutuş) tut; dirsekler gövde yanında sabit.", []),
           ("Dambılı omuza doğru kaldır, aşağıda kolu tam aç.", []),
           ("Gövdeni sallamadan çalış.", [])],
    hata=["Gövdeyi geriye yaslayıp kaldırmak.",
          "Dirsekleri öne atmak: iş omuza kayar."])

FORM["incline_curl"] = _h(
    ipucu=[("Kollar gövdenin arkasında aşağı sarkar; kas aşağıda gerilmiş durumda başlar.", []),
           ("Dirsekleri sabit tutup dambılları omuza kaldır.", []),
           ("Aşağıda kolları tam aç.", ["wolf2023"])],
    hata=["Dirsekleri öne taşıyarak hareketi kısaltmak.",
          "Dambılları sallayarak kaldırmak."])

FORM["preacher"] = _h(
    ipucu=[("Üst kolun minderde; dirsekler minderin üst kenarında olsun.", []),
           ("Aşağıda kolu tam açma, dirseği kilitleme; yukarıda omuz öne gitmesin.", []),
           ("İnerken kontrolü koru; yükü bırakıp düşürme.", [])],
    hata=["Aşağıda ani bırakıp dirseği zorlamak.",
          "Yukarıda omuzu öne atmak."])

FORM["wrist"] = _h(
    ipucu=[("Ön kolların uyluk üstünde destekli, eller diz ucundan sarkar.", []),
           ("Yalnızca bileği hareket ettir; avuç içi yukarı bakar.", []),
           ("Hafif yükle yüksek tekrar yap, hareketi tam açıklıkta kontrollü tamamla.", [])],
    hata=["Ön kolu uyluktan kaldırıp kolla yardım etmek.",
          "Çok ağır yükle bileği sallamak."])

FORM["skull"] = _h(
    ipucu=[("Üst kollar sabit ve tavana doğru; yalnızca dirsekler bükülüp açılır.", []),
           ("Barı alnının ya da biraz gerisinin hizasına indir.", []),
           ("Dirsekleri dışarı açmamaya çalış.", [])],
    hata=["Dirsekleri yana açıp üst kolları oynatmak.",
          "Çok ağır yükle bileği ya da dirseği zorlamak."])

FORM["overhead"] = _h(
    ipucu=[("Kollar başın üstünde; dirsekler kulağa yakın ve sabit.", ["maeo2023"]),
           ("Dambılı başın arkasına kontrollü indir, tam açarak yukarı it.", []),
           ("Gövdeyi sabit tut, belini yaylandırma.", [])],
    hata=["Dirsekleri yana açmak.",
          "Belini geriye yaylandırmak."])

FORM["pushdown"] = _h(
    ipucu=[("Dirsekler gövde yanında sabit; yalnızca ön kol aşağı iner.", []),
           ("Aşağıda kolu tam aç, kısaca bekle.", []),
           ("Yukarı çıkarken kontrollü bırak.", [])],
    hata=["Gövdeyle yüke bastırmak.",
          "Dirsekleri öne arkaya oynatmak."])

# ------------------------------------------------------------------ bacak
FORM["squat"] = _h(
    ipucu=[("Bar sırtında; ayaklar omuz genişliğinden biraz geniş, parmak uçları hafif dışa.", []),
           ("Dizler ayak uçlarıyla aynı yöne gitsin, içe çökmesin; ayak tabanı yerde.", []),
           ("Kalça diz hizasına ya da biraz altına inecek şekilde derin çömel; derin çömelme sağlıklı dizler için zararlı bulunmadı.", ["hartmann2013", "escamilla2001_diz"]),
           ("Dizlerinin ayak ucunu biraz geçmesi normal; dizi geride tutmaya zorlamak yükü kalçaya ve bele kaydırır.", ["fry2003"])],
    hata=["Dizleri içe çökertmek.",
          "Çok öne eğilip belini yuvarlamak.",
          "Yarım squat: derinliği kesmek iç bacak ve kalça kazanımını azaltır."])

FORM["hack"] = _h(
    ipucu=[("Sırtın ve kalçan minderde; ayaklar platformun ortasında, omuz genişliğinde.", []),
           ("Dizler ayak uçları yönünde; dizi kilitlemeden yukarı çık.", []),
           ROM],
    hata=["Kalçayı minderden kaldırmak.",
          "Dizleri içe çökertmek."])

FORM["leg_press"] = _h(
    ipucu=[("Sırtın ve kalçan minderde kalsın; ayaklar platformda omuz genişliğinde.", []),
           ("Dizler ayak uçlarıyla aynı yönde; alt noktada kalçan minderden kalkmasın.", []),
           ("Tepede dizleri tam kilitleme.", [])],
    hata=["Kalçayı minderden kaldırıp belini yuvarlamak.",
          "Dizleri içe çökertmek."])

FORM["bulgarian"] = _h(
    ipucu=[("Arka ayağın bankta; ön ayak, inişte diz ayağın üstüne gelecek kadar ileride.", []),
           ("Gövdeni dik tut; iniş dikey olsun.", []),
           ("İtişi ön ayağın tamamıyla, özellikle topuktan yap.", [])],
    hata=["Ön ayağı çok yakın tutup dizi öne atmak.",
          "Arka ayakla itmek."])

FORM["leg_ext"] = _h(
    ipucu=[("Dizin makine ekseniyle hizalı; sırtın minderde.", []),
           ("Yukarıda bacağı tam aç, kısaca sıkıp kontrollü indir.", []),
           ("Kalçanı koltuktan kaldırma.", [])],
    hata=["Yükü hızla fırlatmak.",
          "Kalçayı koltuktan kaldırmak."])

FORM["rdl"] = _h(
    ipucu=[("Dizler hafif bükülü sabit kalır; hareket kalçanın geriye gitmesiyle başlar.", []),
           ("Bar bacağa yakın iner; sırt düz, omurga nötr.", ["edington2018"]),
           ("Arka bacakta gerilme hissedince dur ve kalçanı öne iterek kalk.", [])],
    hata=["Dizleri çok bükerek squat'a çevirmek.",
          "Belini yuvarlamak."])

FORM["back_ext"] = _h(
    ipucu=[("Pedin üst kenarı kalça kemiğinin hemen altında kalsın; kalçan pedin üstünden rahatça bükülebilmeli.", []),
           ("Gövdeni kalçadan bükerek indir, sırtın düz kalsın; arka bacakta gerilme hissedince dur.", []),
           ("Kalçanı sıkarak gövdeni bacaklarınla bir çizgiye gelene kadar kaldır; daha yukarı çıkma.", []),
           ROM],
    hata=["Tepede gövdeyi bacak çizgisinin üstüne kaldırıp beli fazla kavislendirmek.",
          "Hızla inip sallanarak çıkmak.",
          "Pedi kalça kemiğinin üstüne almak: kalça bükülemez, iş bele kalır."])

FORM["leg_curl"] = _h(
    ipucu=[("Oturarak yapılan leg curl arka bacağı uzun boyda çalıştırır; bir çalışmada yüzüstü yapılana göre daha çok büyüme sağladı.", ["maeo2021"]),
           ("Kalçanı koltukta sabit tut, topuklarla aşağı ve geriye çek.", []),
           ("Yukarıda tam açıp kontrollü ver.", [])],
    hata=["Kalçayı koltuktan kaldırmak.",
          "Yükü ani fırlatmak."])

FORM["leg_curl_yat"] = _h(
    ipucu=[("Kalçanı bankta bastır; topuklarla kalçana doğru çek.", []),
           ("Üstte kısa bekle, kontrollü bırak.", []),
           ("Hareketi tam açıklıkta tamamla.", ["wolf2023"])],
    hata=["Kalçayı yukarı kaldırıp belini kavisletmek.",
          "Ağırlığı hızla bırakmak."])

FORM["hip_thrust"] = _h(
    ipucu=[("Üst sırtın bankın kenarında; ayaklar kalçaya yakın ve yerde.", []),
           ("Çenen göğse yakın; tepede kalçanı sık, belini yaylandırma.", []),
           ("Kaval kemiklerin tepede yere yakın dik olsun.", [])],
    hata=["Belini yaylandırarak yüksel gibi görünmek.",
          "Dizleri içe çökertmek."])

FORM["calf"] = _h(
    ipucu=[("Topuğu mümkün olduğunca yükselt, tepede bekle; aşağıda topuğu tam indir.", ["kinoshita2023"]),
           ("Diz düzken yapılan calf raise, baldırı oturarak yapılana göre daha çok büyüttü.", ["kinoshita2023"]),
           ("Hareketi sallanmadan, kontrollü yap.", [])],
    hata=["Yarım tekrar: topuğu aşağıda tam indirmemek.",
          "Yaylanarak sekmek."])

FORM["calf_otur"] = _h(
    ipucu=[("Dizlerin 90° bükülü, pedin altında; topuğu tam indir, tepeye kadar kaldır.", []),
           ("Aşağıda baldırda gerilme hisset, tepede bir an bekle.", []),
           ("Bu hareket, ayakta yapılana göre baldırı daha az büyütür; ikisini birlikte yapmak mantıklı.", ["kinoshita2023"])],
    hata=["Yarım tekrar.",
          "Hızlı sekmek."])

# ------------------------------------------------------------------ karın
FORM["karin"] = _h(
    ipucu=[("Dizlerin bükülü, ayakların yerde; ellerini başının yanında hafifçe tut, boynunu çekme.", []),
           ("Üst gövdeni kaldırırken karnını sık; bel yerden ayrılmasın.", []),
           ("Yavaşça in, kontrolü kaybetme.", [])],
    hata=["Başı ellerle öne çekmek.",
          "Hızlı ivmeyle kalkmak."])

FORM["bacak_kaldir"] = _h(
    ipucu=[("Omuzlarını çubuktan uzaklaştır, kollarda salınma olmasın.", []),
           ("Bacakları kalça hizasına ya da daha yukarı kaldırırken karnı sık.", []),
           ("İnerken kontrolü koru.", [])],
    hata=["Sallanarak ivme almak.",
          "Yalnızca kalça bükücülerle çalışmak: kalçayı hafif yukarı kıvır."])

# ------------------------------------------------------------------ kas şeması
# 3B figürün boyanabilen bölgeleri (docs/3d/insan.glb içindeki adlar): (arayüzdeki ad, denetim.py'deki kas).
# Kası olmayan bölgeler (None) program hacmine sayılmaz, yalnızca şemada gösterilir.
KAS_BOLGE = {
    "gogus": ("göğüs", "göğüs"), "on_omuz": ("ön omuz", "omuz"), "yan_omuz": ("yan omuz", "omuz"),
    "arka_omuz": ("arka omuz", "omuz"), "kanat": ("kanat", "sırt"), "ust_sirt": ("üst sırt", "sırt"),
    "trapez": ("trapez", "sırt"), "bel": ("bel", None), "pazu": ("pazu", "pazu"), "arka_kol": ("arka kol", "arka kol"),
    "on_kol": ("ön kol", "ön kol"), "karin": ("karın", "karın"), "yan_karin": ("yan karın", None),
    "kalca": ("kalça", "kalça"), "on_bacak": ("ön bacak", "ön bacak"), "arka_bacak": ("arka bacak", "arka bacak"),
    "baldir": ("baldır", "baldır"),
}
# Hareket -> (ana kaslar, yardımcı kaslar). Program hacmini sayan denetim.KAS_KATKI ile aynıdır (1 = ana, 0,5 = yardımcı);
# test_kas_semasi_hacim_tablosuyla_ayni denetler.
_ITIS = (["gogus"], ["on_omuz", "arka_kol"])
_OMUZ = (["on_omuz", "yan_omuz"], ["arka_kol"])
_CEKIS = (["kanat", "ust_sirt"], ["pazu"])
_ROW = (["kanat", "ust_sirt", "trapez"], ["pazu"])
_SQUAT = (["on_bacak"], ["kalca"])
KASLAR = {
    "bench": _ITIS, "incline": _ITIS, "incline_db": _ITIS, "dips": _ITIS, "fly": (["gogus"], []), "pec_deck": (["gogus"], []),
    "military": _OMUZ, "omuz_press": _OMUZ, "lateral": (["yan_omuz"], []), "delt_fly": (["arka_omuz"], []),
    "ters_pec_deck": (["arka_omuz"], []),
    "deadlift": (["kalca"], ["arka_bacak", "bel", "trapez"]), "barfiks": _CEKIS, "lat": _CEKIS, "lat_dar": _CEKIS,
    "row": _ROW, "kablo_row": _ROW,
    "barbell_curl": (["pazu"], []), "hammer": (["pazu"], []), "incline_curl": (["pazu"], []), "preacher": (["pazu"], []),
    "wrist": (["on_kol"], []), "skull": (["arka_kol"], []), "overhead": (["arka_kol"], []), "pushdown": (["arka_kol"], []),
    "squat": _SQUAT, "hack": _SQUAT, "leg_press": _SQUAT, "bulgarian": _SQUAT, "leg_ext": (["on_bacak"], []),
    "rdl": (["arka_bacak"], ["kalca", "bel"]), "back_ext": (["bel"], ["kalca", "arka_bacak"]),
    "leg_curl": (["arka_bacak"], []), "leg_curl_yat": (["arka_bacak"], []), "hip_thrust": (["kalca"], []),
    "calf": (["baldir"], []), "calf_otur": (["baldir"], []),
    "karin": (["karin"], ["yan_karin"]), "bacak_kaldir": (["karin"], ["yan_karin"]),
}

# 3B model ve lisansı (arayüzde gösterilir)
MODEL = {"ad": "BodyParts3D, © The Database Center for Life Science", "lisans": "CC BY 4.0, uyarlanmıştır",
         "adres": "https://dbarchive.biosciencedbc.jp/en/bodyparts3d/download.html"}

# ------------------------------------------------------------------ ad eşlemesi
# Programda güvenli alternatif adıyla geçen ama aynı hareketi gösteren adlar
ALIAS = {
    "Dumbbell romanian deadlift": "rdl",
    "Dumbbell curl": "hammer",
    "Makinede omuz press": "omuz_press",
    "Destekli dips (makine)": "dips",
}


def ad_anahtar():
    """Programdaki görünen ad -> FORM anahtarı."""
    harita = {v[0]: k for k, v in program.HAREKETLER.items() if k in FORM}
    harita.update(ALIAS)
    return harita


def paket():
    hareketler = {k: {**v, "poz3d": POZ3D[k], "kaslar": dict(zip(("ana", "yardimci"), KASLAR[k]))}
                  for k, v in FORM.items()}
    return {"uyari": UYARI, "kaynaksiz_not": KAYNAKSIZ_NOT, "hareketler": hareketler, "ad_anahtar": ad_anahtar(),
            "kas_adlari": {k: ad for k, (ad, _) in KAS_BOLGE.items()}, "model": MODEL}
