// GitHub Pages'te arayüz, Render'daki Python sunucusuna bağlanır.
// Render adresin farklıysa sadece bu satırı değiştir.
// Yerelde (uvicorn ile) çalışırken boş kalır, aynı sunucu kullanılır.
window.ATAFIT_API = location.hostname.endsWith("github.io") ? "https://atafit.onrender.com" : "";
