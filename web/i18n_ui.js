// web/i18n_ui.js ? T?m Aray?z ??in Otomatik ?ok Dilli ?eviri (TR, EN, DE, ES, FR)
(function () {
  const MAP = {
    en: {
      // PIN & ?st ?ubuk
      "Eri?im Kilidi": "Access Lock",
      "6 haneli ?ifreyi girin": "Enter 6-digit PIN",
      "Ba?lan?yor...": "Connecting...",
      "Ba?lant? koptu, yeniden ba?lan?l?yor...": "Disconnected, reconnecting...",
      "Hava:": "Weather:", "G?rev:": "Tasks:", "Haz?r": "Ready", "Kart:": "Cards:",
      // Alt Men?
      "Sohbet": "Chat", "Kumanda": "Control", "PC": "PC", "Panel": "Dashboard", "Ayarlar": "Settings",
      // Sekme 1: Sohbet
      "Sohbet B?lmeleri": "Chat Sessions", "+ Yeni": "+ New", "Sabitle": "Pin", "Sil": "Delete",
      "?leti?im & Sahneler": "Communication & Scenes",
      "Mesaj": "Text", "Sesli": "Voice", "Live": "Live",
      "?al??ma": "Study", "Ma?": "Match", "Film": "Movie", "Uyku": "Sleep",
      "Sohbet & Kamera": "Chat & Camera", "G?nder": "Send",
      "Mesaj veya /komut yaz...": "Type a message or /command...",
      "Soru ??z": "Solve", "?eviri": "Translate", "Fi??Harcama": "Receipt?Expense",
      // Sekme 2: Kumanda & Medya
      "Mini Medya Oynat?c?": "Mini Media Player", "Yenile": "Refresh",
      "Spotify bilgisi i?in yenile...": "Refresh for Spotify track...",
      "G?z ?fadesi": "Eye Mood",
      "Normal": "Normal", "Mutlu": "Happy", "D???nen": "Thinking", "Uyuyan": "Sleeping", "Uyar?l?": "Alert",
      "Ambiyans & Binaural (0 API)": "Ambience & Binaural (0 API)",
      "Ya?mur": "Rain", "??mine": "Fireplace", "Kafe": "Cafe", "Kapat": "Off",
      "G?vde Kumandas?": "Body Control", "?leri": "Forward", "Sol": "Left", "Dur": "Stop", "Sa?": "Right", "Geri": "Back",
      // Sekme 3: PC & Touchpad
      "Kablosuz Touchpad & Sunum": "Wireless Touchpad & Slides", "H?z:": "Speed:",
      "Parma??n? s?r?kle (Fare)": "Drag finger here (Mouse)",
      "Sol T?k": "Left Click", "Sa? T?k": "Right Click", "Slayt": "Slide",
      "Pano & Dosya Aktar?m?": "Clipboard & File Transfer",
      "Link veya metin...": "Link or text...",
      "PC'de A?": "Open on PC", "PC Panoya At": "Copy to PC", "PC Panoyu Al": "Get PC Clipboard", "PC'ye Dosya At": "Send File to PC",
      "Canl? Ekran & Anons": "Live Screen & Announce",
      "PC hoparl?r?nden anons et...": "Announce on PC speakers...",
      "A??k Pencereler": "Open Windows",
      // Sekme 4: Panel
      "G?revler": "Tasks", "Yeni g?rev ekle...": "Add new task...", "Ekle": "Add",
      "Hat?rlat?c?lar & Al??kanl?klar": "Reminders & Habits",
      "Ayl?k B?t?e": "Monthly Budget", "YKS Net E?risi": "YKS Score Curve",
      "?al??ma & Al??kanl?k Is? Haritas? (12 Hafta)": "Study & Habit Heatmap (12 Weeks)",
      "Durdur": "Stop", "Son Sistem Loglar?": "Recent System Logs",
      "Loglar i?in yenileye bas...": "Press refresh for logs...",
      // Sekme 5: Ayarlar
      "Y?kle": "Load", "T?rk?e Ses": "Turkish Voice", "Ses Profili": "Voice Profile",
      "Yan?t Stili": "Reply Style", "Dil Kilidi": "Language", "G?z Temas?": "Eye Theme",
      "G?z ?ekli": "Eye Shape", "Varsay?lan ?ehir": "Default City", "?ngilizce Ses": "English Voice",
      "Ses H?z? (-25..+45)": "Speech Rate (-25..+45)", "Ses Perdesi (Hz)": "Voice Pitch (Hz)",
      "Haftal?k Hedef (dk)": "Weekly Goal (min)", "Ayl?k B?t?e (TL)": "Monthly Budget (TL)",
      "YKS Hedef": "YKS Target", "Live Uyku (sn)": "Live Sleep (sec)", "Yans?tma Saati": "Reflection Hour",
      "Bulut Yedek Klas?r?": "Cloud Backup Folder",
      "Sessiz Mod": "Silent Mode", "?stte Tut": "Always on Top", "Pil Uyar?s?": "Battery Alerts",
      "N?roendokrin": "Neuroendocrine", "El Takibi": "Hand Tracking", "OLED G?z Ekran?": "OLED Eye Screen",
      "Ayarlar? Kaydet": "Save Settings", "Varsay?lan": "Defaults",
      "Ayarlar kaydedildi.": "Settings saved.", "Varsay?lana d?n?ld?.": "Reset to defaults.",
      "Kopyala": "Copy", "G?nderiliyor...": "Sending...", "Ses i?leniyor...": "Processing audio...",
      "Ba?lant? hatas?": "Connection error", "Bekleyen hat?rlat?c? yok.": "No pending reminders.",
      "Hen?z deneme kayd? yok": "No exam records yet", "Pano bo?.": "Clipboard is empty.",
    },
    de: {
      "Eri?im Kilidi": "Zugriffssperre", "6 haneli ?ifreyi girin": "6-stellige PIN eingeben",
      "Ba?lan?yor...": "Verbinde...", "Sohbet": "Chat", "Kumanda": "Steuerung", "Panel": "Panel", "Ayarlar": "Einstellungen",
      "Sohbet B?lmeleri": "Chat-Sitzungen", "+ Yeni": "+ Neu", "?leti?im & Sahneler": "Kommunikation & Szenen",
      "Mesaj": "Text", "Sesli": "Sprache", "?al??ma": "Lernen", "Ma?": "Spiel", "Film": "Film", "Uyku": "Schlaf",
      "Sohbet & Kamera": "Chat & Kamera", "G?nder": "Senden", "Mesaj veya /komut yaz...": "Nachricht oder /befehl...",
      "Soru ??z": "L?sen", "?eviri": "?bersetzen", "Fi??Harcama": "Beleg?Ausgabe",
      "Mini Medya Oynat?c?": "Medienplayer", "Yenile": "Aktualisieren", "G?z ?fadesi": "Augenausdruck",
      "Mutlu": "Froh", "D???nen": "Nachdenklich", "Uyuyan": "Schlafend", "Uyar?l?": "Alarm",
      "G?vde Kumandas?": "Steuerung", "?leri": "Vor", "Sol": "Links", "Dur": "Stopp", "Sa?": "Rechts", "Geri": "Zur?ck",
      "G?revler": "Aufgaben", "Yeni g?rev ekle...": "Neue Aufgabe...", "Ekle": "Hinzuf?gen",
      "Ayl?k B?t?e": "Monatsbudget", "Durdur": "Stopp", "Son Sistem Loglar?": "Systemprotokolle",
      "Y?kle": "Laden", "Dil Kilidi": "Sprache", "Sessiz Mod": "Lautlos", "?stte Tut": "Immer oben",
      "Pil Uyar?s?": "Akkuwarnung", "El Takibi": "Hand-Tracking", "OLED G?z Ekran?": "OLED-Augenbildschirm",
      "Ayarlar? Kaydet": "Speichern", "Varsay?lan": "Standard", "Ayarlar kaydedildi.": "Einstellungen gespeichert.",
    },
    es: {
      "Eri?im Kilidi": "Bloqueo", "6 haneli ?ifreyi girin": "Introduce el PIN de 6 d?gitos",
      "Ba?lan?yor...": "Conectando...", "Sohbet": "Chat", "Kumanda": "Control", "Panel": "Panel", "Ayarlar": "Ajustes",
      "Sohbet B?lmeleri": "Sesiones de Chat", "+ Yeni": "+ Nueva", "?leti?im & Sahneler": "Comunicaci?n y Escenas",
      "Mesaj": "Texto", "Sesli": "Voz", "?al??ma": "Estudio", "Ma?": "Partido", "Film": "Pel?cula", "Uyku": "Sue?o",
      "Sohbet & Kamera": "Chat y C?mara", "G?nder": "Enviar", "Mesaj veya /komut yaz...": "Escribe un mensaje o /comando...",
      "Mini Medya Oynat?c?": "Reproductor", "Yenile": "Actualizar", "G?z ?fadesi": "Expresi?n",
      "G?revler": "Tareas", "Yeni g?rev ekle...": "A?adir tarea...", "Ekle": "A?adir",
      "Ayl?k B?t?e": "Presupuesto Mensual", "Durdur": "Detener", "Son Sistem Loglar?": "Registros del Sistema",
      "Y?kle": "Cargar", "Dil Kilidi": "Idioma", "Sessiz Mod": "Modo Silencio", "?stte Tut": "Siempre visible",
      "Pil Uyar?s?": "Alerta de Bater?a", "El Takibi": "Seguimiento de Manos", "OLED G?z Ekran?": "Pantalla OLED",
      "Ayarlar? Kaydet": "Guardar", "Varsay?lan": "Por defecto", "Ayarlar kaydedildi.": "Ajustes guardados.",
    },
    fr: {
      "Eri?im Kilidi": "Verrouillage", "6 haneli ?ifreyi girin": "Entrez le code PIN ? 6 chiffres",
      "Ba?lan?yor...": "Connexion...", "Sohbet": "Chat", "Kumanda": "Contr?le", "Panel": "Panneau", "Ayarlar": "Param?tres",
      "Sohbet B?lmeleri": "Sessions de Chat", "+ Yeni": "+ Nouveau", "?leti?im & Sahneler": "Communication & Sc?nes",
      "Mesaj": "Texte", "Sesli": "Voix", "?al??ma": "?tude", "Ma?": "Match", "Film": "Film", "Uyku": "Sommeil",
      "Sohbet & Kamera": "Chat & Cam?ra", "G?nder": "Envoyer", "Mesaj veya /komut yaz...": "Message ou /commande...",
      "Mini Medya Oynat?c?": "Lecteur M?dia", "Yenile": "Actualiser", "G?z ?fadesi": "Expression",
      "G?revler": "T?ches", "Yeni g?rev ekle...": "Nouvelle t?che...", "Ekle": "Ajouter",
      "Ayl?k B?t?e": "Budget Mensuel", "Durdur": "Arr?ter", "Son Sistem Loglar?": "Journaux Syst?me",
      "Y?kle": "Charger", "Dil Kilidi": "Langue", "Sessiz Mod": "Mode Silencieux", "?stte Tut": "Toujours au premier plan",
      "Pil Uyar?s?": "Alerte Batterie", "El Takibi": "Suivi des Mains", "OLED G?z Ekran?": "?cran OLED",
      "Ayarlar? Kaydet": "Enregistrer", "Varsay?lan": "D?faut", "Ayarlar kaydedildi.": "Param?tres enregistr?s.",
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

  window.applyUiLang = function (code) {
    const lang = (code && (code === "tr" || MAP[code])) ? code : "tr";
    const dict = lang === "tr" ? null : MAP[lang];
    document.documentElement.lang = lang;
    localStorage.setItem("r_ui_lang", lang);

    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        const p = n.parentElement;
        if (!p || ["SCRIPT", "STYLE", "CODE", "PRE", "TEXTAREA"].includes(p.tagName)) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    const nodes = [];
    let cur;
    while ((cur = walker.nextNode())) nodes.push(cur);
    nodes.forEach(n => translateTextNode(n, dict));
    document.querySelectorAll("[placeholder],[title]").forEach(el => translateAttrs(el, dict));
  };

  document.addEventListener("DOMContentLoaded", () => {
    const saved = localStorage.getItem("r_ui_lang");
    if (saved && saved !== "tr") window.applyUiLang(saved);
  });
})();
