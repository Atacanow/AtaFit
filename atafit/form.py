"""Hareket gösterimi: programdaki hareketlerin yandan çubuk figür animasyonları, ipuçları ve sık yapılan hatalar.

Bu bir öğretici gösterimdir; kullanıcının kendi formunu değerlendirmez. Tıbbi teşhis koymaz.

Her hareketin iki pozu vardır (baslangic, bitis); tarayıcı bu iki poz arasında oynatır. Pozlar eklem açıları ya da
ayak/el hedefleri olarak verilir, diz ve dirsek iki kemikli ters kinematikle hesaplanır (docs/form.js aynı
hesabı yapar; tests/test_atafit.py ikisini karşılaştırır ve her pozun fiziksel olarak mümkün olduğunu doğrular).

Poz alanları (tuval 240 x 160, zemin y=150, yüz sağa bakar, açılar aşağıdan saat yönünde derece:
0 aşağı, 90 sağ, 180 yukarı, 270 sol):
  p   kalça [x, y]           t   gövde açısı (kalçadan omza)      hd  baş eğimi
  an  ayak bileği hedefi     kb  diz tarafı (+1 öne/yukarı)       h, s  uyluk ve kaval açısı (an yerine)
  an2, kb2, ft2  arka bacak  ft  ayak açısı (varsayılan 90)
  w   el hedefi (mutlak)     wr  el hedefi (omza göre)            eb  dirsek tarafı
  a, f  üst kol ve ön kol açısı (w yerine)     duz  kol düz ve kısalmış (yan düzlemde hareket)
  ke  el açısı (bileğin ucunda 7 birim)
Önden görünüş (on=1; yana açılan kollar için): cx, ys (omuz y), yp (kalça y), sw, fw, tur ("ayakta", "egik" ya da "yatay"),
  u, f (sağ üst kol ve ön kolun açısı; sol kol aynadaki karşılığı)
İpucu satırları [metin, [kaynak kimlikleri]]; kaynağı olmayan ipuçları genel antrenman tekniğidir.
"""
import math

from . import program

# Uzuv boyları; docs/form.js içindeki L ile aynı olmalı
L = dict(govde=34, uyluk=29, kaval=29, ust=19, on=18, ayak=11, bas=6.5, boyun=5, el=7)
TUVAL = (240, 160)
ZEMIN = 150

AYAK = [100, 146]
AYAKTA = dict(p=[100, 88], t=180, an=AYAK, kb=1, ft=90)

UYARI = ("Bu bir hareket gösterimidir; senin formunu değerlendirmez. Ağrı hissedersen ya da hareketten emin değilsen "
         "bir antrenörden destek al. Animasyonun hızı gösterim içindir, antrenman temposu değildir.")
KAYNAKSIZ_NOT = "Kaynağı yazılmayan ipuçları genel antrenman tekniğidir; tek tek hakemli çalışmaya dayanmaz."

# ------------------------------------------------------------------ yardımcılar
PERDE = [("c", 78, 126, 78, 150), ("c", 134, 126, 134, 150)]          # düz bank ayakları
BANK = [("m", 66, 124, 142, 124)] + PERDE
HALTER = "halter"


def _pozlar(bas, bit):
    return bas, {**bas, **bit}


def _h(bas, bit, mobilya=(), agirlik=None, kablo=None, ayaklik=False, ipucu=(), hata=(), ad=None):
    b, s = _pozlar(bas, bit)
    d = dict(baslangic=b, bitis=s, mobilya=[list(m) for m in mobilya], agirlik=agirlik, ipucu=[list(i) for i in ipucu],
             hata=list(hata))
    if kablo:
        d["kablo"] = list(kablo)
    if ayaklik:
        d["ayaklik"] = True
    return d


ROM = ("Hareketi tam açıklıkta yap: en alçak noktaya kadar in, en üstte tam aç.", ["wolf2023", "schoenfeld_grgic2020"])

FORM = {}

# ------------------------------------------------------------------ göğüs
FORM["bench"] = _h(
    dict(p=[124, 118], t=270, an=[150, 146], kb=1, wr=[1, -36.5], eb=-1),
    dict(wr=[14, -9]),
    mobilya=BANK, agirlik=HALTER,
    ipucu=[("Kürek kemiklerini geri ve aşağı sık, bankta sabit tut; omuzların öne yuvarlanmasın.", []),
           ("Tutuşunu omuz genişliğinin yaklaşık 1,5 katını geçirmeden seç; daha dar tutuş ve geri çekilmiş kürek kemikleri omuz yükünü azalttı.", ["green2007", "noteboom2024"]),
           ("Barı kontrollü indir, göğsün alt kısmına değdir ve omuzlarına doğru hafif çapraz bir yolla it; deneyimli kaldırıcılar barı daha yavaş indirip omza yakın bir yol izliyor.", ["madsen1984"]),
           ROM],
    hata=["Barı göğüste zıplatmak: bar göğse dokunup kontrollü geri dönmeli.",
          "Kalçayı bankdan kaldırmak: ayakların yerde, kalçan bankta kalsın."])

FORM["incline"] = _h(
    dict(p=[128, 116], t=235, an=[150, 146], kb=1, wr=[3, -35], eb=-1),
    dict(wr=[12, -8]),
    mobilya=[("m", 134, 124, 92, 96), ("m", 112, 124, 138, 124), ("c", 120, 126, 120, 150), ("c", 100, 106, 100, 150)],
    agirlik=HALTER,
    ipucu=[("Bank eğimini orta tut (yaklaşık 30-45°); çok dik olursa iş omuza kayar.", []),
           ("Bar üst göğse insin; omuz kuşağını geri ve aşağı sabit tut.", []),
           ROM],
    hata=["Başı bankdan kaldırıp boynu öne uzatmak.", "Barı boyna doğru indirmek."])

FORM["incline_db"] = {**FORM["incline"], "agirlik": "dambil", "ipucu": [
    list(i) for i in [("Dambılları omuz hizasında başlat, üst göğse doğru birbirine yaklaşarak it.", []),
                      ("Aşağıda dirsekler gövdenin biraz gerisinde kalsın; dambıllar omuz çizgisinin altına düşmesin.", []),
                      ROM]],
    "bitis": {**FORM["incline"]["bitis"], "wr": [10, -10]}}

FORM["fly"] = _h(
    dict(on=1, tur="yatay", ys=118, yp=118, sw=11, u=176, f=178),
    dict(u=84, f=90),
    mobilya=[("m", 76, 126, 124, 126), ("c", 84, 128, 84, 150), ("c", 116, 128, 116, 150)], agirlik="dambil",
    ipucu=[("Dirsekleri hafif bükülü sabit tut; hareket omuzdan gelsin, dirsek bükülüp açılmasın.", []),
           ("Dambıllar göğüs hizasına inince dur; daha aşağı inmek omuz önünü fazla zorlar.", []),
           ("Yukarı çıkarken dambılları kucaklar gibi birbirine yaklaştır.", [])],
    hata=["Hareketi press'e çevirmek: dirsekleri büküp yük kaldırmak.", "Dambılları omuz hizasının altına düşürmek."])

FORM["dips"] = _h(
    dict(p=[101, 66], t=165, an=[86, 108], kb=1, w=[110, 70], eb=1),
    dict(p=[100, 80]),
    mobilya=[("m", 103, 70, 117, 70), ("c", 124, 70, 124, 150)],
    ipucu=[("Göğüs için gövdeni hafif öne eğ, dirsekler hafif yana açılsın.", []),
           ("Omuzların dirseklerin biraz üstüne gelene kadar in; daha derine inme.", []),
           ("Omuzlarını kulaklarından uzak tut, sıkıştırma.", [])],
    hata=["Omuzları kulağa doğru yükseltmek.", "Çok derine inip omuz önünde gerilme hissetmek: ağrı varsa dur."])

# ------------------------------------------------------------------ omuz
FORM["military"] = _h(
    dict(AYAKTA, wr=[10, -3], eb=-1),
    dict(wr=[2, -36]),
    agirlik=HALTER,
    ipucu=[("Bar çene hizasında başlar; çenen geri giderek barın yolunu açar.", []),
           ("Kalçanı ve kaslarını sık, belini aşırı kavisletme; kaburgalar aşağıda kalsın.", []),
           ("Bar tepede kulakların hizasında, gövdenin tam üstünde kilitlenir.", [])],
    hata=["Belini geriye yaylandırıp bu hareketi göğüs presine çevirmek.", "Bacaklarla itip barı sallamak."])

FORM["omuz_press"] = _h(
    dict(p=[110, 108], t=186, an=[140, 146], kb=1, w=[118, 70], eb=-1),
    dict(w=[116, 40]),
    mobilya=[("m", 90, 112, 130, 112), ("m", 101, 112, 97, 66), ("c", 118, 14, 118, 112)],
    agirlik=HALTER,
    ipucu=[("Sırtını minderde tut; bar yüz hizasında başlar, alnının önünden geçer.", []),
           ("Dirsekler barın hafif önünde kalsın; tam kilitlemeden önce dur.", []),
           ROM],
    hata=["Sırtı minderden ayırıp belini kavisletmek.", "Barı aşağıda çok alçaltmak ve omuzu zorlamak."])

FORM["lateral"] = _h(
    dict(on=1, tur="ayakta", ys=54, yp=88, sw=11, fw=8, u=6, f=8),
    dict(u=86, f=92),
    agirlik="dambil",
    ipucu=[("Dirsekler hafif bükülü; dambılları yana ve hafif öne doğru, omuz hizasına kadar kaldır.", []),
           ("Dambılın küçük parmak tarafı hafif yukarıda olsun; sallanmadan, gövdeyi sabit tut.", []),
           ("İnerken kontrolü kaybetme; yükü bırakıp düşürme.", [])],
    hata=["Omuzları kulağa çekip yükselterek kaldırmak (trapez devreye girer).", "Gövdeyi sallayarak ivme almak."])

FORM["delt_fly"] = _h(
    dict(on=1, tur="egik", ys=72, yp=88, sw=11, fw=8, u=3, f=3),
    dict(u=84, f=90),
    agirlik="dambil",
    ipucu=[("Kalçadan öne eğil, sırtını düz tut; dambıllar omuzların altından başlasın.", []),
           ("Kolları dirsekler hafif bükülü olarak yana aç, kürek kemiklerini çok sıkma.", []),
           ("Üstte durup yükü kontrollü indir.", [])],
    hata=["Gövdeyi kaldırıp sallanarak ivme almak.", "Kolları çok yukarı çıkarıp sırt ortasını çalıştırmak."])

# ------------------------------------------------------------------ sırt
FORM["deadlift"] = _h(
    dict(p=[76, 115], t=118, an=[100, 146], kb=1, wr=[-3, 36.5], eb=-1),
    dict(p=[100, 88], t=180, wr=[1, 35]),
    mobilya=[("c", 20, 150, 220, 150)], agirlik="halter",
    ipucu=[("Bar ayağın ortasının üstünde başlar, kaval kemiğine yakın kalır; göğüs açık, omurga nötr.", ["edington2018"]),
           ("Barı çekmeden önce kollarını gergin al; yükü bacaklarla yerden ittirerek kaldır.", []),
           ("Tepede kalçanı öne sık, belini geriye yaylandırma.", [])],
    hata=["Belini yuvarlamak: omurga çok bükülürse dur, yükü azalt.", "Barı vücuttan uzaklaştırmak."])

FORM["barfiks"] = _h(
    dict(p=[104, 102], t=170, h=0, s=-70, w=[110, 32], eb=-1),
    dict(p=[87, 71], t=165),
    mobilya=[("o", 110, 32, 2.5), ("c", 150, 32, 150, 150), ("c", 110, 32, 150, 32)],
    ipucu=[("Çubuğu omuz genişliğinde, avuç içi sana dönük (chin-up) tut; omuzlar kulağından uzak.", []),
           ("Çekişi dirseklerini aşağı ve gövdeye doğru sürerek yap.", []),
           ("Aşağıda kolları tam açıp kontrollü in.", [])],
    hata=["Bacaklarla sallanarak ivme almak.", "Yarım tekrar: aşağıda kolları açmamak."])

FORM["lat"] = _h(
    dict(p=[120, 112], t=195, an=[142, 146], kb=1, w=[126, 48], eb=1),
    dict(w=[124, 82]),
    mobilya=[("m", 104, 118, 140, 118), ("m", 130, 100, 150, 100), ("c", 126, 8, 126, 40)],
    kablo=[126, 8], agirlik="tutamak",
    ipucu=[("Hafif geriye yaslan, göğsünü yukarı aç; barı üst göğse doğru çek.", []),
           ("Çekişi dirseklerini aşağı ve yana sürerek yap, omuzları kulaklardan uzak tut.", []),
           ("Yukarı çıkarken kollarını tam aç, ama omuzların yukarı çekilmesine izin verme.", [])],
    hata=["Gövdeyle öne arkaya sallanmak.", "Barı ensenin arkasına çekmek."])

FORM["lat_dar"] = {**FORM["lat"], "ipucu": [
    list(i) for i in [("Dar tutamağı (V-bar) göğse yakın çek; dirsekler gövdenin yanından geçsin.", []),
                      ("Hafif geriye yaslan, göğüs yukarıda kalsın.", []),
                      ("Yukarıda kolları tam aç, kontrollü bırak.", [])]]}

FORM["row"] = _h(
    dict(p=[78, 98], t=120, an=[100, 146], kb=1, wr=[-3, 36], eb=-1),
    dict(wr=[-10, 13]),
    agirlik="halter",
    ipucu=[("Kalçadan öne eğil, sırt düz; bar dizlerinin altında asılı başlar.", []),
           ("Barı alt göğüs ya da karın hizasına dirsekleri arkaya sürerek çek.", []),
           ("Gövde açını koru; tekrar boyunca belin sabit kalsın.", [])],
    hata=["Her tekrarda gövdeyi yukarı kaldırıp ivme almak.", "Sırtı yuvarlamak."])

FORM["kablo_row"] = _h(
    dict(p=[88, 120], t=178, an=[125, 130], kb=1, wr=[34, 12], eb=-1),
    dict(wr=[8, 22]),
    mobilya=[("m", 70, 124, 100, 124), ("c", 132, 130, 132, 150), ("c", 132, 100, 190, 100)],
    kablo=[190, 100], agirlik="tutamak",
    ipucu=[("Gövdeni dik tut; çekerken omuzlarını geri ve aşağı sık.", []),
           ("Tutamağı karnına doğru çek, dirsekler gövdenin yanından geçsin.", []),
           ("Öne uzanırken sırtını yuvarlama.", [])],
    hata=["Çekerken geriye yatmak.", "Omuzları kulağa çekmek."])

# ------------------------------------------------------------------ kol
FORM["barbell_curl"] = _h(
    dict(AYAKTA, a=3, f=3),
    dict(f=150),
    agirlik="ez",
    ipucu=[("Dirsekler gövdenin yanında sabit; yalnızca ön kol hareket etsin.", []),
           ("Yukarıda kasa kısaca odaklan, aşağıda kolu tam aç.", [ROM[1][0]]),
           ("Gövdeni dik tut, yükü sallamadan kaldır.", [])],
    hata=["Gövdeyi geriye yaslayıp kaldırmak.", "Dirsekleri öne atmak: iş omuza kayar."])

FORM["hammer"] = {**FORM["barbell_curl"], "agirlik": "dambil", "ipucu": [
    list(i) for i in [("Avuç içleri birbirine dönük (çekiç tutuş) tut; dirsekler gövde yanında sabit.", []),
                      ("Dambılı omuza doğru kaldır, aşağıda kolu tam aç.", []),
                      ("Gövdeni sallamadan çalış.", [])]]}

FORM["incline_curl"] = _h(
    dict(p=[118, 112], t=215, an=[140, 146], kb=1, a=0, f=0),
    dict(f=150),
    mobilya=[("m", 114, 115, 91, 83), ("m", 100, 120, 130, 120), ("c", 124, 122, 124, 150)],
    agirlik="dambil",
    ipucu=[("Kollar gövdenin arkasında aşağı sarkar; kas aşağıda gerilmiş durumda başlar.", []),
           ("Dirsekleri sabit tutup dambılları omuza kaldır.", []),
           ("Aşağıda kolları tam aç.", [ROM[1][0]])],
    hata=["Dirsekleri öne taşıyarak hareketi kısaltmak.", "Dambılları sallayarak kaldırmak."])

FORM["preacher"] = _h(
    dict(p=[96, 114], t=186, an=[126, 146], kb=1, a=45, f=45),
    dict(f=150),
    mobilya=[("m", 96, 90, 122, 114), ("m", 80, 118, 112, 118), ("c", 100, 120, 100, 150)],
    agirlik="ez",
    ipucu=[("Üst kolun minderde; dirsekler minderin üst kenarında olsun.", []),
           ("Aşağıda kolu tam açma, dirseği kilitleme; yukarıda omuz öne gitmesin.", []),
           ("İnerken kontrolü koru; yükü bırakıp düşürme.", [])],
    hata=["Aşağıda ani bırakıp dirseği zorlamak.", "Yukarıda omuzu öne atmak."])

FORM["wrist"] = _h(
    dict(p=[94, 116], t=135, h=90, s=0, a=15, f=85, ke=40),
    dict(ke=140),
    agirlik="dambil",
    ipucu=[("Ön kolların uyluk üstünde destekli, eller diz ucundan sarkar.", []),
           ("Yalnızca bileği hareket ettir; avuç içi yukarı bakar.", []),
           ("Hafif yükle yüksek tekrar yap, hareketi tam açıklıkta kontrollü tamamla.", [])],
    hata=["Ön kolu uyluktan kaldırıp kolla yardım etmek.", "Çok ağır yükle bileği sallamak."])

FORM["skull"] = _h(
    dict(p=[124, 118], t=270, an=[150, 146], kb=1, a=190, f=190),
    dict(f=327),
    mobilya=BANK, agirlik="ez",
    ipucu=[("Üst kollar sabit ve tavana doğru; yalnızca dirsekler bükülüp açılır.", []),
           ("Barı alnının ya da biraz gerisinin hizasına indir.", []),
           ("Dirsekleri dışarı açmamaya çalış.", [])],
    hata=["Dirsekleri yana açıp üst kolları oynatmak.", "Çok ağır yükle bileği ya da dirseği zorlamak."])

FORM["overhead"] = _h(
    dict(AYAKTA, a=176, f=176),
    dict(f=340),
    agirlik="dambil",
    ipucu=[("Kollar başın üstünde; dirsekler kulağa yakın ve sabit.", ["maeo2023"]),
           ("Dambılı başın arkasına kontrollü indir, tam açarak yukarı it.", []),
           ("Gövdeyi sabit tut, belini yaylandırma.", [])],
    hata=["Dirsekleri yana açmak.", "Belini geriye yaylandırmak."])

FORM["pushdown"] = _h(
    dict(AYAKTA, t=176, a=3, f=140),
    dict(f=5),
    kablo=[118, 18], agirlik="tutamak",
    ipucu=[("Dirsekler gövde yanında sabit; yalnızca ön kol aşağı iner.", []),
           ("Aşağıda kolu tam aç, kısaca bekle.", []),
           ("Yukarı çıkarken kontrollü bırak.", [])],
    hata=["Gövdeyle yüke bastırmak.", "Dirsekleri öne arkaya oynatmak."])

# ------------------------------------------------------------------ bacak
FORM["squat"] = _h(
    dict(p=[100, 88], t=175, an=[100, 146], kb=1, wr=[-4, 2], eb=1),
    dict(p=[76, 118], t=140),
    agirlik=HALTER,
    ipucu=[("Bar sırtında; ayaklar omuz genişliğinden biraz geniş, parmak uçları hafif dışa.", []),
           ("Dizler ayak uçlarıyla aynı yöne gitsin, içe çökmesin; ayak tabanı yerde.", []),
           ("Kalça diz hizasına ya da biraz altına inecek şekilde derin çömel; derin çömelme sağlıklı dizler için zararlı bulunmadı.",
            ["hartmann2013", "escamilla2001_diz"]),
           ("Dizlerinin ayak ucunu biraz geçmesi normal; dizi geride tutmaya zorlamak yükü kalçaya ve bele kaydırır.", ["fry2003"])],
    hata=["Dizleri içe çökertmek.", "Çok öne eğilip belini yuvarlamak.", "Yarım squat: derinliği kesmek iç bacak ve kalça kazanımını azaltır."])

FORM["hack"] = _h(
    dict(p=[85, 92], t=205, an=[105, 146], kb=1, wr=[10, 28], eb=-1),
    dict(p=[97, 117]),
    mobilya=[("m", 56, 50, 90, 122), ("c", 98, 150, 122, 138)],
    ipucu=[("Sırtın ve kalçan minderde; ayaklar platformun ortasında, omuz genişliğinde.", []),
           ("Dizler ayak uçları yönünde; dizi kilitlemeden yukarı çık.", []),
           ROM],
    hata=["Kalçayı minderden kaldırmak.", "Dizleri içe çökertmek."])

FORM["leg_press"] = _h(
    dict(p=[80, 112], t=225, an=[120, 72], kb=1, wr=[14, 14], eb=-1),
    dict(an=[105, 87]),
    mobilya=[("m", 56, 92, 74, 112), ("m", 66, 118, 92, 118), ("c", 84, 124, 150, 52)],
    ayaklik=True,
    ipucu=[("Sırtın ve kalçan minderde kalsın; ayaklar platformda omuz genişliğinde.", []),
           ("Dizler ayak uçlarıyla aynı yönde; alt noktada kalçan minderden kalkmasın.", []),
           ("Tepede dizleri tam kilitleme.", [])],
    hata=["Kalçayı minderden kaldırıp belini yuvarlamak.", "Dizleri içe çökertmek."])

FORM["bulgarian"] = _h(
    dict(p=[104, 93], t=175, an=[125, 146], kb=1, an2=[70, 108], kb2=1, ft2=270, wr=[1, 35], eb=-1),
    dict(p=[100, 118]),
    mobilya=[("m", 52, 114, 84, 114), ("c", 58, 114, 58, 150), ("c", 78, 114, 78, 150)],
    agirlik="dambil",
    ipucu=[("Arka ayağın bankta; ön ayak, inişte diz ayağın üstüne gelecek kadar ileride.", []),
           ("Gövdeni dik tut; iniş dikey olsun.", []),
           ("İtişi ön ayağın tamamıyla, özellikle topuktan yap.", [])],
    hata=["Ön ayağı çok yakın tutup dizi öne atmak.", "Arka ayakla itmek."])

FORM["leg_ext"] = _h(
    dict(p=[100, 112], t=186, h=90, s=5, wr=[10, 24], eb=-1),
    dict(s=88),
    mobilya=[("m", 86, 118, 124, 118), ("m", 96, 116, 92, 76), ("c", 108, 124, 108, 150)],
    ipucu=[("Dizin makine ekseniyle hizalı; sırtın minderde.", []),
           ("Yukarıda bacağı tam aç, kısaca sıkıp kontrollü indir.", []),
           ("Kalçanı koltuktan kaldırma.", [])],
    hata=["Yükü hızla fırlatmak.", "Kalçayı koltuktan kaldırmak."])

FORM["rdl"] = _h(
    dict(AYAKTA, wr=[1, 35], eb=-1),
    dict(p=[74, 96], t=115, wr=[-2, 36]),
    agirlik="halter",
    ipucu=[("Dizler hafif bükülü sabit kalır; hareket kalçanın geriye gitmesiyle başlar.", []),
           ("Bar bacağa yakın iner; sırt düz, omurga nötr.", ["edington2018"]),
           ("Arka bacakta gerilme hissedince dur ve kalçanı öne iterek kalk.", [])],
    hata=["Dizleri çok bükerek squat'a çevirmek.", "Belini yuvarlamak."])

FORM["leg_curl"] = _h(
    dict(p=[100, 112], t=186, h=90, s=88, wr=[10, 24], eb=-1),
    dict(s=-8),
    mobilya=[("m", 86, 118, 124, 118), ("m", 96, 116, 92, 76), ("c", 108, 124, 108, 150)],
    ipucu=[("Oturarak yapılan leg curl arka bacağı uzun boyda çalıştırır; bir çalışmada yüzüstü yapılana göre daha çok büyüme sağladı.", ["maeo2021"]),
           ("Kalçanı koltukta sabit tut, topuklarla aşağı ve geriye çek.", []),
           ("Yukarıda tam açıp kontrollü ver.", [])],
    hata=["Kalçayı koltuktan kaldırmak.", "Yükü ani fırlatmak."])

FORM["leg_curl_yat"] = _h(
    dict(p=[96, 118], t=90, h=270, s=270, wr=[12, 6], eb=-1),
    dict(s=190),
    mobilya=[("m", 22, 124, 142, 124), ("c", 34, 126, 34, 150), ("c", 130, 126, 130, 150)],
    ipucu=[("Kalçanı bankta bastır; topuklarla kalçana doğru çek.", []),
           ("Üstte kısa bekle, kontrollü bırak.", []),
           ("Hareketi tam açıklıkta tamamla.", [ROM[1][0]])],
    hata=["Kalçayı yukarı kaldırıp belini kavisletmek.", "Ağırlığı hızla bırakmak."])

FORM["hip_thrust"] = _h(
    dict(p=[108, 134], t=245, an=[140, 146], kb=1, wr=[31, 14], eb=-1),
    dict(p=[112, 106], t=290, wr=[32, -12]),
    mobilya=[("m", 62, 124, 86, 124), ("c", 74, 124, 74, 150)],
    agirlik=HALTER,
    ipucu=[("Üst sırtın bankın kenarında; ayaklar kalçaya yakın ve yerde.", []),
           ("Çenen göğse yakın; tepede kalçanı sık, belini yaylandırma.", []),
           ("Kaval kemiklerin tepede yere yakın dik olsun.", [])],
    hata=["Belini yaylandırarak yüksel gibi görünmek.", "Dizleri içe çökertmek."])

FORM["calf"] = _h(
    dict(AYAKTA, wr=[1, 35], eb=-1),
    dict(p=[104.7, 81], an=[104.7, 139], ft=35),
    ipucu=[("Topuğu mümkün olduğunca yükselt, tepede bekle; aşağıda topuğu tam indir.", ["kinoshita2023"]),
           ("Diz düzken yapılan calf raise, baldırı oturarak yapılana göre daha çok büyüttü.", ["kinoshita2023"]),
           ("Hareketi sallanmadan, kontrollü yap.", [])],
    hata=["Yarım tekrar: topuğu aşağıda tam indirmemek.", "Yaylanarak sekmek."])

FORM["calf_otur"] = _h(
    dict(p=[100, 98], t=180, an=[130.5, 141.5], kb=1, ft=120, wr=[1, 35], eb=-1),
    dict(an=[132.2, 128.2], ft=45),
    mobilya=[("m", 84, 106, 116, 106), ("k", 118, 88, 24, 6), ("c", 108, 142, 156, 142)],
    ipucu=[("Dizlerin 90° bükülü, pedin altında; topuğu tam indir, tepeye kadar kaldır.", []),
           ("Aşağıda baldırda gerilme hisset, tepede bir an bekle.", []),
           ("Bu hareket, ayakta yapılana göre baldırı daha az büyütür; ikisini birlikte yapmak mantıklı.", ["kinoshita2023"])],
    hata=["Yarım tekrar.", "Hızlı sekmek."])

# ------------------------------------------------------------------ karın
FORM["karin"] = _h(
    dict(p=[110, 143], t=270, an=[140, 146], kb=1, wr=[-8, -8], eb=1),
    dict(t=235, hd=-12),
    mobilya=[("c", 20, 150, 220, 150)],
    ipucu=[("Dizlerin bükülü, ayakların yerde; ellerini başının yanında hafifçe tut, boynunu çekme.", []),
           ("Üst gövdeni kaldırırken karnını sık; bel yerden ayrılmasın.", []),
           ("Yavaşça in, kontrolü kaybetme.", [])],
    hata=["Başı ellerle öne çekmek.", "Hızlı ivmeyle kalkmak."])

FORM["bacak_kaldir"] = _h(
    dict(p=[108, 91], t=176, h=3, s=3, w=[110, 20], eb=1),
    dict(h=88, s=85),
    mobilya=[("o", 110, 20, 2.5), ("c", 150, 20, 150, 150), ("c", 110, 20, 150, 20)],
    ipucu=[("Omuzlarını çubuktan uzaklaştır, kollarda salınma olmasın.", []),
           ("Bacakları kalça hizasına ya da daha yukarı kaldırırken karnı sık.", []),
           ("İnerken kontrolü koru.", [])],
    hata=["Sallanarak ivme almak.", "Yalnızca kalça bükücülerle çalışmak: kalçayı hafif yukarı kıvır."])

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
    return {"olculer": L, "tuval": list(TUVAL), "uyari": UYARI, "kaynaksiz_not": KAYNAKSIZ_NOT,
            "hareketler": FORM, "ad_anahtar": ad_anahtar()}


# ------------------------------------------------------------------ iskelet (docs/form.js ile aynı)
def _yon(d):
    r = math.radians(d)
    return (math.sin(r), math.cos(r))


def _ik(A, B, l1, l2, taraf):
    dx, dy = B[0] - A[0], B[1] - A[1]
    d = math.hypot(dx, dy) or 1e-9
    dd = min(l1 + l2 - 0.01, max(abs(l1 - l2) + 0.01, d))
    ux, uy = dx / d, dy / d
    a = (l1 * l1 - l2 * l2 + dd * dd) / (2 * dd)
    h = math.sqrt(max(l1 * l1 - a * a, 0))
    return ([A[0] + ux * a + taraf * h * uy, A[1] + uy * a - taraf * h * ux],
            [A[0] + ux * dd, A[1] + uy * dd], d - dd)


def iskelet(p):
    t = _yon(p["t"])
    omuz = [p["p"][0] + L["govde"] * t[0], p["p"][1] + L["govde"] * t[1]]
    b = _yon(p["t"] + p.get("hd", 0))
    fark_bacak = 0
    if "h" in p:
        h, s = _yon(p["h"]), _yon(p["s"])
        diz = [p["p"][0] + L["uyluk"] * h[0], p["p"][1] + L["uyluk"] * h[1]]
        ayak = [diz[0] + L["kaval"] * s[0], diz[1] + L["kaval"] * s[1]]
    else:
        diz, ayak, fark_bacak = _ik(p["p"], p["an"], L["uyluk"], L["kaval"], p["kb"])
    diz2 = ayak2 = None
    if "an2" in p:
        diz2, ayak2, _ = _ik(p["p"], p["an2"], L["uyluk"], L["kaval"], p.get("kb2", p["kb"]))
    fark_kol = 0
    if "a" in p:
        a, f = _yon(p["a"]), _yon(p["f"])
        dirsek = [omuz[0] + L["ust"] * a[0], omuz[1] + L["ust"] * a[1]]
        bilek = [dirsek[0] + L["on"] * f[0], dirsek[1] + L["on"] * f[1]]
    else:
        hedef = p["w"] if "w" in p else [omuz[0] + p["wr"][0], omuz[1] + p["wr"][1]]
        if p.get("duz"):
            o = L["ust"] / (L["ust"] + L["on"])
            dirsek = [omuz[0] + (hedef[0] - omuz[0]) * o, omuz[1] + (hedef[1] - omuz[1]) * o]
            bilek = list(hedef)
        else:
            dirsek, bilek, fark_kol = _ik(omuz, hedef, L["ust"], L["on"], p["eb"])
    if "ke" in p:
        e = _yon(p["ke"])
        el = [bilek[0] + L["el"] * e[0], bilek[1] + L["el"] * e[1]]
    else:
        el = bilek
    ft, ft2 = _yon(p.get("ft", 90)), _yon(p.get("ft2", 90))
    n = dict(kalca=list(p["p"]), omuz=omuz, boyun=[omuz[0] + L["boyun"] * b[0], omuz[1] + L["boyun"] * b[1]],
             bas=[omuz[0] + (L["boyun"] + L["bas"]) * b[0], omuz[1] + (L["boyun"] + L["bas"]) * b[1]],
             diz=diz, ayak=ayak, parmak=[ayak[0] + L["ayak"] * ft[0], ayak[1] + L["ayak"] * ft[1]],
             dirsek=dirsek, bilek=bilek, el=el, fark_bacak=fark_bacak, fark_kol=fark_kol)
    if diz2:
        n.update(diz2=diz2, ayak2=ayak2, parmak2=[ayak2[0] + L["ayak"] * ft2[0], ayak2[1] + L["ayak"] * ft2[1]])
    return n


def iskelet_on(p):
    cx, sw, fw = p.get("cx", 100), p.get("sw", 11), p.get("fw", 8)
    R, Lk = [cx + sw, p["ys"]], [cx - sw, p["ys"]]
    u, f = _yon(p["u"]), _yon(p["f"])
    eR = [R[0] + L["ust"] * u[0], R[1] + L["ust"] * u[1]]
    wR = [eR[0] + L["on"] * f[0], eR[1] + L["on"] * f[1]]

    def ay(x):
        return [2 * cx - x[0], x[1]]
    yat, egik = p.get("tur") == "yatay", p.get("tur") == "egik"
    return dict(bas=[cx, p["ys"] + 4] if egik else [cx, p["ys"] - L["boyun"] - L["bas"] - (2 if yat else 0)],
                boyun=[cx, p["ys"]] if egik else [cx, p["ys"] - L["boyun"]],
                omuz=R, omuz2=Lk, kalca=[cx, p["yp"]], dirsek=eR, dirsek2=ay(eR), bilek=wR, bilek2=ay(wR),
                el=wR, el2=ay(wR), fark_bacak=0, fark_kol=0,
                **({} if yat else dict(ayak=[cx + fw, 146], ayak2=[cx - fw, 146])))


def kontrol(anahtar):
    """Bir hareketin iki pozunun fiziksel olarak mümkün olup olmadığını denetler; sorunları listeler."""
    sorunlar = []
    h = FORM[anahtar]
    for ad in ("baslangic", "bitis"):
        n = (iskelet_on if h[ad].get("on") else iskelet)(h[ad])
        if n["fark_bacak"] > 0.6:
            sorunlar.append(f"{anahtar}/{ad}: bacak hedefe yetişmiyor ({n['fark_bacak']:.1f})")
        if n["fark_kol"] > 0.6:
            sorunlar.append(f"{anahtar}/{ad}: kol hedefe yetişmiyor ({n['fark_kol']:.1f})")
        for k, v in n.items():
            if isinstance(v, list) and len(v) == 2:
                if not (0 <= v[0] <= TUVAL[0] and -4 <= v[1] <= ZEMIN + 2):
                    sorunlar.append(f"{anahtar}/{ad}: {k} tuvalin dışında {[round(x, 1) for x in v]}")
    return sorunlar
