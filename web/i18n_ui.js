// web/i18n_ui.js — Automatic multi-language UI translation (TR, EN, DE, ES, FR)
(function () {
  const MAP = {
    en: {
      // PIN & Header
      "Erişim Kilidi": "Access Lock",
      "6 haneli şifreyi girin": "Enter 6-digit PIN",
      "Bağlanıyor...": "Connecting...",
      "Bağlantı kontrol ediliyor...": "Checking connection...",
      "Bağlantı koptu, yeniden bağlanılıyor...": "Disconnected, reconnecting...",
      "Hava:": "Weather:",
      "Görev:": "Tasks:",
      "Hazır": "Ready",
      "Kart:": "Cards:",
      "Bildirimleri aç": "Enable notifications",
      // Bottom Nav
      "Sohbet": "Chat",
      "Kumanda": "Control",
      "PC": "PC",
      "Panel": "Dashboard",
      "Ayarlar": "Settings",
      // Desktop Header & Sidebar
      "Yeni Sohbet": "New Chat",
      "Telefon Bağlantısı (QR)": "Phone Connection (QR)",
      "Aynı Wi-Fi ağındayken telefonunun kamerasıyla okut.": "Scan with your phone camera on the same Wi-Fi.",
      "QR yükleniyor...": "Loading QR...",
      "Linki Kopyala": "Copy Link",
      "Gündem": "Headlines",
      "Teknoloji": "Tech",
      "Spor": "Sports",
      "Haber Oku": "Read News",
      "GS Maçı": "GS Match",
      "Pomo Durum": "Pomo Status",
      "Görevler": "Tasks",
      "Tekrar": "Review",
      // Tab 1: Chat
      "Sohbet Bölmeleri": "Chat Sessions",
      "+ Yeni": "+ New",
      "Sabitle": "Pin",
      "Sil": "Delete",
      "İletişim & Sahneler": "Communication & Scenes",
      "Mesaj": "Text",
      "Sesli": "Voice",
      "Live": "Live",
      "Çalışma": "Study",
      "Maç": "Match",
      "Film": "Movie",
      "Uyku": "Sleep",
      "Sohbet & Kamera": "Chat & Camera",
      "Gönder": "Send",
      "Mesaj veya /komut yaz...": "Type a message or /command...",
      "Sesli Not Kaydet": "Record Voice Note",
      "Soru Çöz": "Solve",
      "Çeviri": "Translate",
      "Fiş→Harcama": "Receipt→Expense",
      // Tab 2: Control & Media
      "Mini Medya Oynatıcı": "Mini Media Player",
      "Yenile": "Refresh",
      "Spotify bilgisi için yenile...": "Refresh for Spotify track...",
      "Göz İfadesi": "Eye Mood",
      "Normal": "Normal",
      "Mutlu": "Happy",
      "Düşünen": "Thinking",
      "Uyuyan": "Sleeping",
      "Uyarılı": "Alert",
      "Ambiyans & Binaural (0 API)": "Ambience & Binaural (0 API)",
      "Yağmur": "Rain",
      "Şömine": "Fireplace",
      "Kafe": "Cafe",
      "Kapat": "Off",
      "Gövde Kumandası": "Body Control",
      "İleri": "Forward",
      "Sol": "Left",
      "Dur": "Stop",
      "Sağ": "Right",
      "Geri": "Back",
      // Tab 3: PC & Touchpad
      "Kablosuz Touchpad & Sunum": "Wireless Touchpad & Slides",
      "Hız:": "Speed:",
      "Parmağını sürükle (Fare)": "Drag finger here (Mouse)",
      "Sol Tık": "Left Click",
      "Sağ Tık": "Right Click",
      "Slayt": "Slide",
      "Pano & Dosya Aktarımı": "Clipboard & File Transfer",
      "Link veya metin...": "Link or text...",
      "PC'de Aç": "Open on PC",
      "PC Panoya At": "Copy to PC",
      "PC Panoyu Al": "Get PC Clipboard",
      "PC'ye Dosya At": "Send File to PC",
      "Canlı Ekran & Anons": "Live Screen & Announce",
      "PC hoparlöründen anons et...": "Announce on PC speakers...",
      "Açık Pencereler": "Open Windows",
      // Tab 4: Dashboard
      "Yeni görev ekle...": "Add new task...",
      "Ekle": "Add",
      "Hatırlatıcılar & Alışkanlıklar": "Reminders & Habits",
      "Aylık Bütçe": "Monthly Budget",
      "YKS Net Eğrisi": "YKS Score Curve",
      "Çalışma & Alışkanlık Isı Haritası (12 Hafta)": "Study & Habit Heatmap (12 Weeks)",
      "Durdur": "Stop",
      "Son Sistem Logları": "Recent System Logs",
      "Loglar için yenileye bas...": "Press refresh for logs...",
      // Tab 5: Settings
      "Yükle": "Load",
      "Arayüz Dili": "UI Language",
      "Türkçe Ses": "Turkish Voice",
      "Ses Profili": "Voice Profile",
      "Yanıt Stili": "Reply Style",
      "Dil Kilidi": "Reply Language",
      "Göz Teması": "Eye Theme",
      "Göz Şekli": "Eye Shape",
      "Varsayılan Şehir": "Default City",
      "İngilizce Ses": "English Voice",
      "Ses Hızı (-25..+45)": "Speech Rate (-25..+45)",
      "Ses Perdesi (Hz)": "Voice Pitch (Hz)",
      "Haftalık Hedef (dk)": "Weekly Goal (min)",
      "Aylık Bütçe (TL)": "Monthly Budget (TL)",
      "YKS Hedef": "YKS Target",
      "Live Uyku (sn)": "Live Sleep (sec)",
      "Yansıtma Saati": "Reflection Hour",
      "Bulut Yedek Klasörü": "Cloud Backup Folder",
      "Sessiz Mod": "Silent Mode",
      "Üstte Tut": "Always on Top",
      "Pil Uyarısı": "Battery Alerts",
      "Nöroendokrin": "Neuroendocrine",
      "El Takibi": "Hand Tracking",
      "OLED Göz Ekranı": "OLED Eye Screen",
      "Ayarları Kaydet": "Save Settings",
      "Varsayılan": "Defaults",
      "Ayarlar kaydedildi.": "Settings saved.",
      "Varsayılana dönüldü.": "Reset to defaults.",
      "Varsayılan ayarlara dönüldü.": "Reset to defaults.",
      // Command Center
      "Sahneler": "Scenes",
      "Günlük & Raporlar": "Daily & Reports",
      "Ambiyans & Medya": "Ambience & Media",
      "Sistem & Bakım": "System & Maintenance",
      "Çalıştır": "Run",
      "Sustur": "Mute",
      "Mobil Panel": "Mobile Panel",
      "Kokpit": "Cockpit",
      "Sabah": "Morning",
      "Akşam": "Evening",
      "Haftalık Rapor": "Weekly Report",
      "Faturalar": "Bills",
      "Zayıf Konular": "Weak Topics",
      "SM-2 Tekrar": "SM-2 Review",
      "Ambiyans Kapat": "Stop Ambience",
      "Çalan": "Now Playing",
      "Loglar": "Logs",
      "Eklentiler": "Plugins",
      "Hafıza Kontrol": "Memory Check",
      "İndirilenler (Önizle)": "Downloads (Preview)",
      "Yedek Zip": "Backup Zip",
      "Panik": "Panic",
      "Kopyala": "Copy",
      "Temizle": "Clear",
      "Bağlantı Testi": "Connection Test",
      "Serbest mesaj veya /komut yazıp Enter'a bas...": "Type a message or /command and press Enter...",
      "Komut seçin veya yukarıdaki kutudan gönderin...": "Pick a command or type one above...",
      "Gönderiliyor...": "Sending...",
      "Ses işleniyor...": "Processing audio...",
      "Bağlantı hatası": "Connection error",
      "Bekleyen hatırlatıcı yok.": "No pending reminders.",
      "Henüz deneme kaydı yok": "No exam records yet",
      "Pano boş.": "Clipboard is empty.",
    },
    de: {
      "Erişim Kilidi": "Zugriffssperre",
      "6 haneli şifreyi girin": "6-stellige PIN eingeben",
      "Bağlanıyor...": "Verbinde...",
      "Sohbet": "Chat", "Kumanda": "Steuerung", "Panel": "Panel", "Ayarlar": "Einstellungen",
      "Sohbet Bölmeleri": "Chat-Sitzungen", "+ Yeni": "+ Neu",
      "İletişim & Sahneler": "Kommunikation & Szenen",
      "Mesaj": "Text", "Sesli": "Sprache", "Çalışma": "Lernen", "Maç": "Spiel", "Film": "Film", "Uyku": "Schlaf",
      "Sohbet & Kamera": "Chat & Kamera", "Gönder": "Senden", "Mesaj veya /komut yaz...": "Nachricht oder /befehl...",
      "Soru Çöz": "Lösen", "Çeviri": "Übersetzen", "Fiş→Harcama": "Beleg→Ausgabe",
      "Mini Medya Oynatıcı": "Medienplayer", "Yenile": "Aktualisieren", "Göz İfadesi": "Augenausdruck",
      "Mutlu": "Froh", "Düşünen": "Nachdenklich", "Uyuyan": "Schlafend", "Uyarılı": "Alarm",
      "Gövde Kumandası": "Steuerung", "İleri": "Vor", "Sol": "Links", "Dur": "Stopp", "Sağ": "Rechts", "Geri": "Zurück",
      "Görevler": "Aufgaben", "Yeni görev ekle...": "Neue Aufgabe...", "Ekle": "Hinzufügen",
      "Aylık Bütçe": "Monatsbudget", "Durdur": "Stopp", "Son Sistem Logları": "Systemprotokolle",
      "Yükle": "Laden", "Arayüz Dili": "Oberflächensprache", "Dil Kilidi": "Antwortsprache",
      "Sessiz Mod": "Lautlos", "Üstte Tut": "Immer oben", "Pil Uyarısı": "Akkuwarnung",
      "El Takibi": "Hand-Tracking", "OLED Göz Ekranı": "OLED-Augenbildschirm",
      "Ayarları Kaydet": "Speichern", "Varsayılan": "Standard", "Ayarlar kaydedildi.": "Einstellungen gespeichert.",
    },
    es: {
      "Erişim Kilidi": "Bloqueo",
      "6 haneli şifreyi girin": "Introduce el PIN de 6 dígitos",
      "Bağlanıyor...": "Conectando...",
      "Sohbet": "Chat", "Kumanda": "Control", "Panel": "Panel", "Ayarlar": "Ajustes",
      "Sohbet Bölmeleri": "Sesiones de Chat", "+ Yeni": "+ Nueva",
      "İletişim & Sahneler": "Comunicación y Escenas",
      "Mesaj": "Texto", "Sesli": "Voz", "Çalışma": "Estudio", "Maç": "Partido", "Film": "Película", "Uyku": "Sueño",
      "Sohbet & Kamera": "Chat y Cámara", "Gönder": "Enviar", "Mesaj veya /komut yaz...": "Escribe un mensaje o /comando...",
      "Mini Medya Oynatıcı": "Reproductor", "Yenile": "Actualizar", "Göz İfadesi": "Expresión",
      "Görevler": "Tareas", "Yeni görev ekle...": "Añadir tarea...", "Ekle": "Añadir",
      "Aylık Bütçe": "Presupuesto Mensual", "Durdur": "Detener", "Son Sistem Logları": "Registros del Sistema",
      "Yükle": "Cargar", "Arayüz Dili": "Idioma de interfaz", "Dil Kilidi": "Idioma de respuesta",
      "Sessiz Mod": "Modo Silencio", "Üstte Tut": "Siempre visible", "Pil Uyarısı": "Alerta de Batería",
      "El Takibi": "Seguimiento de Manos", "OLED Göz Ekranı": "Pantalla OLED",
      "Ayarları Kaydet": "Guardar", "Varsayılan": "Por defecto", "Ayarlar kaydedildi.": "Ajustes guardados.",
    },
    fr: {
      "Erişim Kilidi": "Verrouillage",
      "6 haneli şifreyi girin": "Entrez le code PIN à 6 chiffres",
      "Bağlanıyor...": "Connexion...",
      "Sohbet": "Chat", "Kumanda": "Contrôle", "Panel": "Panneau", "Ayarlar": "Paramètres",
      "Sohbet Bölmeleri": "Sessions de Chat", "+ Yeni": "+ Nouveau",
      "İletişim & Sahneler": "Communication & Scènes",
      "Mesaj": "Texte", "Sesli": "Voix", "Çalışma": "Étude", "Maç": "Match", "Film": "Film", "Uyku": "Sommeil",
      "Sohbet & Kamera": "Chat & Caméra", "Gönder": "Envoyer", "Mesaj veya /komut yaz...": "Message ou /commande...",
      "Mini Medya Oynatıcı": "Lecteur Média", "Yenile": "Actualiser", "Göz İfadesi": "Expression",
      "Görevler": "Tâches", "Yeni görev ekle...": "Nouvelle tâche...", "Ekle": "Ajouter",
      "Aylık Bütçe": "Budget Mensuel", "Durdur": "Arrêter", "Son Sistem Logları": "Journaux Système",
      "Yükle": "Charger", "Arayüz Dili": "Langue de l'interface", "Dil Kilidi": "Langue de réponse",
      "Sessiz Mod": "Mode Silencieux", "Üstte Tut": "Toujours au premier plan", "Pil Uyarısı": "Alerte Batterie",
      "El Takibi": "Suivi des Mains", "OLED Göz Ekranı": "Écran OLED",
      "Ayarları Kaydet": "Enregistrer", "Varsayılan": "Défaut", "Ayarlar kaydedildi.": "Paramètres enregistrés.",
    }
  };

  function translateTextNode(node, dict) {
    if (!node || !node.nodeValue) return;
    if (node._origText === undefined) node._origText = node.nodeValue;
    const raw = node._origText;
    const trimmed = raw.trim();
    if (!trimmed) return;
    if (!dict) { node.nodeValue = raw; return; }
    if (dict[trimmed]) {
      node.nodeValue = raw.replace(trimmed, dict[trimmed]);
      return;
    }
    let out = raw;
    for (const [tr, target] of Object.entries(dict)) {
      if (tr.length >= 4 && out.includes(tr)) out = out.replace(tr, target);
    }
    node.nodeValue = out;
  }

  function translateAttrs(el, dict) {
    ["placeholder", "title"].forEach(attr => {
      const k = "_orig_" + attr;
      if (el.hasAttribute(attr)) {
        if (el[k] === undefined) el[k] = el.getAttribute(attr);
        const orig = el[k];
        if (!dict) { el.setAttribute(attr, orig); return; }
        el.setAttribute(attr, dict[orig.trim()] || orig);
      }
    });
  }

  window.getUiLang = function () {
    const saved = localStorage.getItem("r_ui_lang");
    return (saved && (saved === "tr" || MAP[saved])) ? saved : "tr";
  };

  window.applyUiLang = function (code) {
    const lang = (code && (code === "tr" || MAP[code])) ? code : "tr";
    const dict = lang === "tr" ? null : MAP[lang];
    document.documentElement.lang = lang;
    localStorage.setItem("r_ui_lang", lang);

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        const p = n.parentElement;
        if (!p || ["SCRIPT", "STYLE", "CODE", "PRE", "TEXTAREA", "OPTION"].includes(p.tagName)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    const nodes = [];
    let cur;
    while ((cur = walker.nextNode())) nodes.push(cur);
    nodes.forEach(n => translateTextNode(n, dict));
    document.querySelectorAll("[placeholder],[title]").forEach(el => translateAttrs(el, dict));

    ["cfg_ui_lang", "d_ui_lang"].forEach(id => {
      const sel = document.getElementById(id);
      if (sel && sel.value !== lang) sel.value = lang;
    });
  };

  document.addEventListener("DOMContentLoaded", () => {
    const saved = window.getUiLang();
    ["cfg_ui_lang", "d_ui_lang"].forEach(id => {
      const sel = document.getElementById(id);
      if (sel) sel.value = saved;
    });
    if (saved && saved !== "tr") window.applyUiLang(saved);
  });
})();
