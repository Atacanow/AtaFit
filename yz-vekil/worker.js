/* AtaFit yapay zekâ aracısı (Cloudflare Worker).
   Sitenin Gemini anahtarı burada gizli değişken (GEMINI_API_KEY) olarak durur; tarayıcıya hiç gitmez.
   Yalnızca AtaFit sitesinden gelen, izin verilen modele ve sitenin kullandığı biçimdeki istekleri Google'a iletir.
   Origin başlığı tarayıcı dışından taklit edilebildiği için her IP adresi dakikada en fazla DAKIKA_SINIRI istek
   gönderebilir. Sayaç IP başına bir Durable Object'te (Sayac) tutulur; sınır aşılınca 429 döner, istek Google'a gitmez.
   Çok sayıda IP'den gelen saldırıya karşı bütün IP'lerin Google'a giden istekleri de günde GUNLUK_SINIR ile sınırlı
   ("genel" sayaç); dolunca 429 DAILY_LIMIT döner, site o gün hazır cevaplarla devam eder.
   Google'a yalnızca sitenin kullandığı alanlar gider: metin parçaları, sistem talimatı, sıcaklık, çıktı uzunluğu ve
   JSON biçimi. */

const IZINLI_KOKENLER = ["https://atacanow.github.io", "http://127.0.0.1:8765", "http://localhost:8765"];
const MODELLER = ["gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-2.5-flash"];
const EN_BUYUK_GOVDE = 200_000;      // karakter; sitenin en büyük isteği (program bağlamı) bunun çok altında
const EN_BUYUK_BAYT = 4 * EN_BUYUK_GOVDE;   // okurken: UTF-8'de bir karakter en çok 4 bayt, fazlası hiç okunmaz
const EN_FAZLA_CIKTI = 4096;         // token
const DAKIKA_SINIRI = 12;            // IP başına dakikadaki istek; sitedeki bir soru en fazla 3 istek yapar (model sırası)
const PENCERE_MS = 60_000;
const GUNLUK_SINIR = 2000;           // bütün IP'lerin günde Google'a giden isteği (en az ~650 soru)
const GUN_MS = 86_400_000;

// Sabit pencereli sayaç: IP başına (dakikalık) ve bütün site için ("genel", günlük). Sınır ve pencere adresten gelir;
// bu adresi yalnızca aracı çağırır. Durable Object istekleri sırayla işler, yani eşzamanlı istekler sayıyı kaçırmaz.
export class Sayac {
  constructor(durum) { this.durum = durum; }
  async fetch(istek) {
    const a = new URL(istek && istek.url ? istek.url : "https://sayac/").searchParams;
    const sinir = Number(a.get("sinir")) || DAKIKA_SINIRI, pencere = Number(a.get("pencere")) || PENCERE_MS;
    const simdi = Date.now();
    let k = (await this.durum.storage.get("k")) || { bas: simdi, n: 0 };
    if (simdi - k.bas >= pencere) k = { bas: simdi, n: 0 };
    k.n += 1;
    await this.durum.storage.put("k", k);
    await this.durum.storage.setAlarm(k.bas + 2 * pencere);   // iş bitince kayıt silinir
    return new Response(k.n <= sinir ? "izin" : "dur",
      { headers: { "Retry-After": String(Math.max(1, Math.ceil((k.bas + pencere - simdi) / 1000))) } });
  }
  async alarm() { await this.durum.storage.deleteAll(); }
}

async function say(env, ad, sinir, pencere) {
  const sayac = env.SAYAC.get(env.SAYAC.idFromName(ad));
  const y = await sayac.fetch(`https://sayac/?sinir=${sinir}&pencere=${pencere}`);
  return { izin: (await y.text()) === "izin", bekle: y.headers.get("Retry-After") };
}

// Gövdeyi en fazla EN_BUYUK_BAYT okur; büyükse null. Content-Length büyükse hiç okumaz.
async function govdeOku(istek) {
  if (Number(istek.headers.get("Content-Length")) > EN_BUYUK_BAYT) return null;
  if (!istek.body) return "";
  const okuyucu = istek.body.getReader(), parcalar = [];
  let toplam = 0;
  for (;;) {
    const { done, value } = await okuyucu.read();
    if (done) break;
    toplam += value.byteLength;
    if (toplam > EN_BUYUK_BAYT) { await okuyucu.cancel(); return null; }
    parcalar.push(value);
  }
  const tum = new Uint8Array(toplam);
  let i = 0;
  for (const p of parcalar) { tum.set(p, i); i += p.byteLength; }
  return new TextDecoder().decode(tum);
}

// Yalnızca metin parçaları (sitenin gönderdiği tek tür); dosya, görsel ve araç alanları iletilmez
const metinler = parcalar => (Array.isArray(parcalar) ? parcalar : [])
  .filter(p => p && typeof p.text === "string").map(p => ({ text: p.text }));

function basliklar(koken) {
  return {
    "Access-Control-Allow-Origin": IZINLI_KOKENLER.includes(koken) ? koken : IZINLI_KOKENLER[0],
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

const hata = (durum, mesaj, koken) =>
  new Response(JSON.stringify({ error: { status: mesaj } }), {
    status: durum, headers: { ...basliklar(koken), "Content-Type": "application/json" },
  });

export default {
  async fetch(istek, env) {
    const koken = istek.headers.get("Origin") || "";
    if (!IZINLI_KOKENLER.includes(koken)) return hata(403, "ORIGIN_NOT_ALLOWED", koken);
    if (istek.method === "OPTIONS") return new Response(null, { status: 204, headers: basliklar(koken) });
    if (istek.method !== "POST") return hata(405, "METHOD_NOT_ALLOWED", koken);
    if (!env.GEMINI_API_KEY) return hata(500, "KEY_NOT_SET", koken);
    if (!env.SAYAC) return hata(500, "RATE_LIMIT_NOT_SET", koken);   // sınırsız çalışmaz

    if (!(await say(env, istek.headers.get("CF-Connecting-IP") || "bilinmiyor", DAKIKA_SINIRI, PENCERE_MS)).izin) {
      const y = hata(429, "RATE_LIMITED", koken);
      y.headers.set("Retry-After", "60");
      return y;
    }

    const metin = await govdeOku(istek);
    if (metin === null || metin.length > EN_BUYUK_GOVDE) return hata(413, "TOO_LARGE", koken);
    let j;
    try { j = JSON.parse(metin); } catch { return hata(400, "BAD_JSON", koken); }
    const { model, govde } = j || {};
    if (!MODELLER.includes(model) || !govde || !Array.isArray(govde.contents)) return hata(400, "BAD_REQUEST", koken);

    // Yalnızca sitenin kullandığı alanlar iletilir; çıktı uzunluğu sınırlı
    const contents = govde.contents.slice(0, 8)
      .map(c => ({ role: c && c.role === "model" ? "model" : "user", parts: metinler(c && c.parts) }))
      .filter(c => c.parts.length);
    if (!contents.length) return hata(400, "BAD_REQUEST", koken);
    const gelen = govde.generationConfig || {};
    const ayar = { maxOutputTokens: Math.min(Math.max(1, Math.floor(Number(gelen.maxOutputTokens) || 1024)), EN_FAZLA_CIKTI) };
    const sicaklik = Number(gelen.temperature);
    if (gelen.temperature != null && Number.isFinite(sicaklik)) ayar.temperature = Math.min(Math.max(sicaklik, 0), 1);
    if (gelen.responseMimeType === "application/json") ayar.responseMimeType = "application/json";
    const ilet = { contents, generationConfig: ayar };
    const talimat = metinler(govde.system_instruction && govde.system_instruction.parts);
    if (talimat.length) ilet.system_instruction = { parts: talimat };

    // Bütün site için günlük sınır: yalnızca Google'a gidecek geçerli istekler sayılır
    const genel = await say(env, "genel", GUNLUK_SINIR, GUN_MS);
    if (!genel.izin) {
      const y = hata(429, "DAILY_LIMIT", koken);
      y.headers.set("Retry-After", genel.bekle || "3600");
      return y;
    }

    const yanit = await fetch(`https://generativelanguage.googleapis.com/v1beta/models/${model}:generateContent`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-goog-api-key": env.GEMINI_API_KEY },
      body: JSON.stringify(ilet),
    });
    return new Response(yanit.body, {
      status: yanit.status, headers: { ...basliklar(koken), "Content-Type": "application/json" },
    });
  },
};
