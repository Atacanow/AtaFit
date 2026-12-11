// Python sunucusu (api/) yalnızca yerelde (uvicorn ile) aynı adresten kullanılır. Yayındaki site sunucusuz çalışır:
// rapor tarayıcıda üretilir, veriler kullanıcının tarayıcısında kalır. Yayında bir sunucu adresi tanımlanmaz;
// sahibi olunmayan bir adres buraya yazılırsa kullanıcı verisi o adrese gidebilir.
window.ATAFIT_API = "";
// Yapay zekâ aracısının adresi (yz-vekil/worker.js, Cloudflare Worker). Doluysa kullanıcı anahtar girmeden
// yapay zekâ cevabı alır; sitenin Gemini anahtarı aracıda gizli durur. Boşsa "Gelişmiş" bölümünde kendi anahtarını girer.
window.ATAFIT_YZ = "https://atafit-yz.yz-vekil.workers.dev";
