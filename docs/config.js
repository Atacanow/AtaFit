// GitHub Pages'te arayüz, Render'daki Python sunucusuna bağlanır.
// Render adresin farklıysa sadece bu satırı değiştir.
// Yerelde (uvicorn ile) çalışırken boş kalır, aynı sunucu kullanılır.
window.ATAFIT_API = location.hostname.endsWith("github.io") ? "https://atafit.onrender.com" : "";
// Yapay zekâ aracısının adresi (yz-vekil/worker.js, Cloudflare Worker). Doluysa kullanıcı anahtar girmeden
// yapay zekâ cevabı alır; sitenin Gemini anahtarı aracıda gizli durur. Boşsa "Gelişmiş" bölümünde kendi anahtarını girer.
window.ATAFIT_YZ = "https://atafit-yz.yz-vekil.workers.dev";
