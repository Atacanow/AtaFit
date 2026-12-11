/* AtaFit yapay zekâ aracısı (Cloudflare Worker).
   Sitenin Gemini anahtarı burada gizli değişken (GEMINI_API_KEY) olarak durur; tarayıcıya hiç gitmez.
   Yalnızca AtaFit sitesinden gelen, izin verilen modele ve sitenin kullandığı biçimdeki istekleri Google'a iletir.
   Origin başlığı tarayıcı dışından taklit edilebildiği için her IP adresi dakikada en fazla DAKIKA_SINIRI istek
   gönderebilir. Sayaç IP başına bir Durable Object'te (Sayac) tutulur; sınır aşılınca 429 döner, istek Google'a gitmez. */

const IZINLI_KOKENLER = ["https://atacanow.github.io", "http://127.0.0.1:8765", "http://localhost:8765"];
const MODELLER = ["gemini-flash-latest", "gemini-3.5-flash-lite", "gemini-2.5-flash"];
const EN_BUYUK_GOVDE = 200_000;      // bayt; sitenin en büyük isteği (program bağlamı) bunun çok altında
const EN_FAZLA_CIKTI = 4096;         // token
const DAKIKA_SINIRI = 12;            // IP başına dakikadaki istek; sitedeki bir soru en fazla 3 istek yapar (model sırası)
const PENCERE_MS = 60_000;

// IP başına sabit pencereli sayaç. Durable Object istekleri sırayla işler, yani eşzamanlı istekler sayıyı kaçırmaz.
export class Sayac {
  constructor(durum) { this.durum = durum; }
  async fetch() {
    const simdi = Date.now();
    let k = (await this.durum.storage.get("k")) || { bas: simdi, n: 0 };
    if (simdi - k.bas >= PENCERE_MS) k = { bas: simdi, n: 0 };
    k.n += 1;
    await this.durum.storage.put("k", k);
    await this.durum.storage.setAlarm(k.bas + 2 * PENCERE_MS);   // iş bitince kayıt silinir
    return new Response(k.n <= DAKIKA_SINIRI ? "izin" : "dur");
  }
  async alarm() { await this.durum.storage.deleteAll(); }
}

async function izinVar(env, ip) {
  const sayac = env.SAYAC.get(env.SAYAC.idFromName(ip));
  return (await (await sayac.fetch("https://sayac/")).text()) === "izin";
}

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

    if (!(await izinVar(env, istek.headers.get("CF-Connecting-IP") || "bilinmiyor"))) {
      const y = hata(429, "RATE_LIMITED", koken);
      y.headers.set("Retry-After", "60");
      return y;
    }

    const metin = await istek.text();
    if (metin.length > EN_BUYUK_GOVDE) return hata(413, "TOO_LARGE", koken);
    let j;
    try { j = JSON.parse(metin); } catch { return hata(400, "BAD_JSON", koken); }
    const { model, govde } = j || {};
    if (!MODELLER.includes(model) || !govde || !Array.isArray(govde.contents)) return hata(400, "BAD_REQUEST", koken);

    // Yalnızca sitenin kullandığı alanlar iletilir; çıktı uzunluğu sınırlı
    const ayar = { ...(govde.generationConfig || {}) };
    ayar.maxOutputTokens = Math.min(Number(ayar.maxOutputTokens) || 1024, EN_FAZLA_CIKTI);
    const ilet = { contents: govde.contents, generationConfig: ayar };
    if (govde.system_instruction) ilet.system_instruction = govde.system_instruction;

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
