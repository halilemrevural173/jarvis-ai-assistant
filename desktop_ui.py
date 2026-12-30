# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Masaüstü Kontrol Merkezi (Kapanış 'pass' Düzeltmesi + UTF-8 Pin İkonu + Thread-Safe Tray)."""

import os
import re
import sys
import time
import ctypes
import threading
import webbrowser
from ctypes import wintypes
from typing import Optional, Dict, List

import settings
from settings import (
    HAS_PIL, HAS_PYSTRAY, ENABLE_TKINTER_BAR, ENABLE_TRAY_MODE,
    ASSISTANT_NAME, APP_VERSION, HTTP_PORT, VOICE_TR, VOICE_EN,
    VOICE_OPTIONS_TR, VOICE_OPTIONS_EN, VOICE_PROFILES, REPLY_STYLES,
    LANG_LOCKS, EYE_THEMES, EYE_SHAPES, EYE_MOODS,
    get_state, set_state, log_event, pop_ui_alerts, save_settings_atomic,
    get_editable_settings, apply_editable_settings, get_local_ip,
    copy_to_windows_clipboard, read_os_clipboard, generate_qr_matrix,
    get_windows_autostart_status, set_windows_autostart,
)
from audio import speak, set_voice_by_name
from services import analyze_local_file, send_media_key
from commands import process_user_message, get_all_commands_with_plugins

if HAS_PIL:
    from PIL import Image, ImageDraw
if HAS_PYSTRAY:
    import pystray

_hk_thread_id: Optional[int] = None


def _start_global_hotkey_listener():
    if os.name != "nt":
        return

    def _hk_worker():
        global _hk_thread_id
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        MOD_CONTROL, MOD_SHIFT, MOD_ALT = 0x0002, 0x0004, 0x0001
        VK_J, VK_SPACE, WM_HOTKEY = 0x4A, 0x20, 0x0312
        _hk_thread_id = kernel32.GetCurrentThreadId()
        user32.RegisterHotKey(None, 1, MOD_CONTROL | MOD_SHIFT, VK_J)
        user32.RegisterHotKey(None, 2, MOD_ALT, VK_SPACE)
        msg = wintypes.MSG()
        try:
            while get_state("running"):
                res = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if res <= 0:
                    break
                if msg.message == WM_HOTKEY:
                    if msg.wParam == 1:
                        set_state("focus_window_req", int(get_state("focus_window_req") or 0) + 1)
                    elif msg.wParam == 2:
                        set_state("spotlight_req", int(get_state("spotlight_req") or 0) + 1)
        finally:
            user32.UnregisterHotKey(None, 1)
            user32.UnregisterHotKey(None, 2)
            _hk_thread_id = None

    threading.Thread(target=_hk_worker, daemon=True, name="hotkeys").start()


def stop_global_hotkey_listener():
    if os.name == "nt" and _hk_thread_id:
        try:
            ctypes.windll.user32.PostThreadMessageW(_hk_thread_id, 0x0012, 0, 0)
        except Exception:
            pass


def run_tkinter_bar(memory, suite, live_mgr, tools: list):
    if not ENABLE_TKINTER_BAR:
        while get_state("running"):
            time.sleep(0.5)
        return
    import tkinter as tk
    from tkinter import scrolledtext, filedialog, simpledialog

    _start_global_hotkey_listener()
    root = tk.Tk()
    root.title(f"{ASSISTANT_NAME} Kontrol Merkezi {APP_VERSION} (Ctrl+Shift+J | Alt+Space | Ctrl+F)")
    root.geometry("1040x640")
    root.configure(bg="#0b1120")

    top = tk.Frame(root, bg="#111827", pady=8, padx=10)
    top.pack(fill="x")
    status_var = tk.StringVar(value="Hazır")
    tk.Label(top, textvariable=status_var, bg="#111827", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(side="right")

    chat = scrolledtext.ScrolledText(root, bg="#0f172a", fg="#f1f5f9", font=("Segoe UI", 10), relief="flat", padx=10, pady=10, wrap="word")
    chat.tag_config("user", foreground="#38bdf8", font=("Segoe UI", 10, "bold"))
    chat.tag_config("bold", font=("Segoe UI", 10, "bold"), foreground="#e2e8f0")
    chat.tag_config("code", font=("Consolas", 9), background="#020617", foreground="#a5f3fc")
    chat.tag_config("sys", foreground="#94a3b8")
    chat.tag_config("search_hit", background="#0284c7", foreground="#ffffff")

    def append_markdown(who: str, txt: str):
        if who == "Sen":
            chat.insert("end", f"{who}: ", "user")
            chat.insert("end", f"{txt}\n\n")
        elif who == "Sistem":
            chat.insert("end", f"{who}: {txt}\n\n", "sys")
        else:
            chat.insert("end", f"{who}: ", "bold")
            parts = re.split(r"(```[\s\S]*?```)", txt or "")
            for p in parts:
                if p.startswith("```") and p.endswith("```"):
                    inner = re.sub(r"^```\w*\n?", "", p[:-3])
                    chat.insert("end", "\n" + inner.strip() + "\n", "code")
                else:
                    for seg in re.split(r"(\*\*[^*]+\*\*)", p):
                        if seg.startswith("**") and seg.endswith("**") and len(seg) > 4:
                            chat.insert("end", seg[2:-2], "bold")
                        else:
                            chat.insert("end", seg)
            chat.insert("end", "\n\n")
        chat.see("end")

    def open_qr_modal():
        url = f"http://{get_local_ip()}:{HTTP_PORT}"
        win = tk.Toplevel(root)
        win.title("Telefon Bağlantı QR Kodu")
        win.geometry("330x390")
        win.resizable(False, False)
        win.configure(bg="#0b1120")
        win.transient(root)
        tk.Label(win, text="Telefon Kamerasıyla Okut", font=("Segoe UI", 12, "bold"), bg="#0b1120", fg="#38bdf8").pack(pady=(14, 6))
        mat = generate_qr_matrix(url)
        n, cell, pad = len(mat), 7, 20
        cv = tk.Canvas(win, width=n * cell + pad * 2, height=n * cell + pad * 2, bg="#ffffff", highlightthickness=0)
        cv.pack(pady=8)
        for r in range(n):
            for c in range(n):
                if mat[r][c]:
                    cv.create_rectangle(pad + c * cell, pad + r * cell, pad + (c + 1) * cell, pad + (r + 1) * cell, fill="#000", outline="")
        tk.Label(win, text=url, font=("Consolas", 11, "bold"), bg="#0b1120", fg="#e2e8f0").pack(pady=(8, 12))
        tk.Button(win, text="Kapat", command=win.destroy, bg="#1e293b", fg="#e2e8f0", relief="flat", padx=18, pady=5).pack()

    def open_settings_modal():
        cur = get_editable_settings()
        win = tk.Toplevel(root)
        win.title("Jarvis Ayarlar")
        win.geometry("480x590")
        win.resizable(False, False)
        win.configure(bg="#0b1120")
        win.transient(root)
        frm = tk.Frame(win, bg="#0b1120", padx=16, pady=10)
        frm.pack(fill="both", expand=True)
        tr_rev = {v: k for k, v in VOICE_OPTIONS_TR.items()}
        en_rev = {v: k for k, v in VOICE_OPTIONS_EN.items()}
        vars_d = {
            "v_tr": tk.StringVar(value=tr_rev.get(cur["voice_tr"], "Ahmet")),
            "v_en": tk.StringVar(value=en_rev.get(cur["voice_en"], "Andrew")),
            "v_prof": tk.StringVar(value=cur["voice_profile"]),
            "v_style": tk.StringVar(value=cur["reply_style"]),
            "v_lang": tk.StringVar(value=cur["lang_lock"]),
            "v_rate": tk.StringVar(value=str(cur["speech_rate_boost"])),
            "v_pitch": tk.StringVar(value=cur["voice_pitch"]),
            "v_theme": tk.StringVar(value=cur["eye_theme"]),
            "v_shape": tk.StringVar(value=cur["eye_shape"]),
            "v_mood": tk.StringVar(value=cur["eye_mood"]),
            "v_city": tk.StringVar(value=cur["default_city"]),
            "v_target": tk.StringVar(value=str(cur["weekly_target_min"])),
            "v_budget": tk.StringVar(value=str(cur["monthly_budget_tl"])),
            "v_yks": tk.StringVar(value=cur["yks_target_date"]),
            "v_sleep": tk.StringVar(value=str(cur["live_sleep_sec"])),
            "v_cloud": tk.StringVar(value=cur["backup_cloud_dir"]),
            "v_refhr": tk.StringVar(value=str(cur["reflection_hour"])),
        }
        rows_spec = [
            ("Türkçe Ses", tk.OptionMenu(frm, vars_d["v_tr"], *VOICE_OPTIONS_TR.keys())),
            ("İngilizce Ses", tk.OptionMenu(frm, vars_d["v_en"], *VOICE_OPTIONS_EN.keys())),
            ("Ses Profili", tk.OptionMenu(frm, vars_d["v_prof"], *VOICE_PROFILES.keys())),
            ("Yanıt Stili", tk.OptionMenu(frm, vars_d["v_style"], *REPLY_STYLES)),
            ("Dil Kilidi", tk.OptionMenu(frm, vars_d["v_lang"], *LANG_LOCKS)),
            ("Ses Hızı", tk.Entry(frm, textvariable=vars_d["v_rate"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Ses Perdesi (Hz)", tk.Entry(frm, textvariable=vars_d["v_pitch"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Göz Teması", tk.OptionMenu(frm, vars_d["v_theme"], *EYE_THEMES.keys())),
            ("Göz Şekli", tk.OptionMenu(frm, vars_d["v_shape"], *EYE_SHAPES)),
            ("Göz İfadesi", tk.OptionMenu(frm, vars_d["v_mood"], *EYE_MOODS)),
            ("Şehir", tk.Entry(frm, textvariable=vars_d["v_city"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Haftalık Hedef (dk)", tk.Entry(frm, textvariable=vars_d["v_target"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Aylık Bütçe (TL)", tk.Entry(frm, textvariable=vars_d["v_budget"], bg="#1e293b", fg="#fff", relief="flat")),
            ("YKS Tarih", tk.Entry(frm, textvariable=vars_d["v_yks"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Live Uyku (sn)", tk.Entry(frm, textvariable=vars_d["v_sleep"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Yansıtma Saati", tk.Entry(frm, textvariable=vars_d["v_refhr"], bg="#1e293b", fg="#fff", relief="flat")),
            ("Bulut Yedek Klasörü", tk.Entry(frm, textvariable=vars_d["v_cloud"], bg="#1e293b", fg="#fff", relief="flat")),
        ]
        for idx, (lbl_t, widget) in enumerate(rows_spec):
            tk.Label(frm, text=lbl_t, bg="#0b1120", fg="#cbd5e1", font=("Segoe UI", 9)).grid(row=idx, column=0, sticky="w", pady=1)
            if isinstance(widget, tk.OptionMenu):
                widget.configure(bg="#1e293b", fg="#38bdf8", highlightthickness=0, relief="flat", font=("Segoe UI", 8, "bold"))
            widget.grid(row=idx, column=1, sticky="ew", padx=(10, 0), pady=1)
        frm.columnconfigure(1, weight=1)

        v_sil = tk.BooleanVar(value=cur["silent_mode"])
        v_top = tk.BooleanVar(value=cur["always_on_top"])
        v_bat = tk.BooleanVar(value=cur["battery_alerts"])
        v_neu = tk.BooleanVar(value=cur["neuro_enabled"])
        v_auto = tk.BooleanVar(value=get_windows_autostart_status())
        chk_f = tk.Frame(win, bg="#0b1120", padx=12, pady=4)
        chk_f.pack(fill="x")
        for t_c, vc in (("Sessiz", v_sil), ("Üstte", v_top), ("Pil", v_bat), ("Nöro", v_neu), ("Oto Başlat", v_auto)):
            tk.Checkbutton(chk_f, text=t_c, variable=vc, bg="#0b1120", fg="#e2e8f0", selectcolor="#1e293b").pack(side="left", padx=6)

        def do_save():
            pitch_val = vars_d["v_pitch"].get().strip()
            if pitch_val and not re.fullmatch(r"[+-]?\d+Hz", pitch_val, flags=re.I):
                append_markdown("Sistem", f"Uyarı: Geçersiz ses perdesi '{pitch_val}'; eski değer korundu.")
            apply_editable_settings({
                "voice_tr": VOICE_OPTIONS_TR.get(vars_d["v_tr"].get(), VOICE_TR),
                "voice_en": VOICE_OPTIONS_EN.get(vars_d["v_en"].get(), VOICE_EN),
                "voice_profile": vars_d["v_prof"].get(),
                "reply_style": vars_d["v_style"].get(),
                "lang_lock": vars_d["v_lang"].get(),
                "speech_rate_boost": vars_d["v_rate"].get(),
                "voice_pitch": pitch_val,
                "eye_theme": vars_d["v_theme"].get(),
                "eye_shape": vars_d["v_shape"].get(),
                "eye_mood": vars_d["v_mood"].get(),
                "default_city": vars_d["v_city"].get(),
                "weekly_target_min": vars_d["v_target"].get(),
                "monthly_budget_tl": vars_d["v_budget"].get(),
                "yks_target_date": vars_d["v_yks"].get(),
                "live_sleep_sec": vars_d["v_sleep"].get(),
                "reflection_hour": vars_d["v_refhr"].get(),
                "backup_cloud_dir": vars_d["v_cloud"].get(),
                "silent_mode": v_sil.get(), "always_on_top": v_top.get(),
                "battery_alerts": v_bat.get(), "neuro_enabled": v_neu.get(),
            })
            if os.name == "nt" and v_auto.get() != get_windows_autostart_status():
                append_markdown("Sistem", set_windows_autostart(v_auto.get()))
            append_markdown("Sistem", "Ayarlar kaydedildi.")
            win.destroy()

        bf = tk.Frame(win, bg="#0b1120", pady=8)
        bf.pack()
        tk.Button(bf, text="Kaydet", command=do_save, bg="#0284c7", fg="#fff", relief="flat", padx=16, pady=5).pack(side="left", padx=5)
        tk.Button(bf, text="Varsayılan", command=lambda: (apply_editable_settings({}, reset_defaults=True), win.destroy()), bg="#1e293b", fg="#e2e8f0", relief="flat", padx=12, pady=5).pack(side="left", padx=5)
        tk.Button(bf, text="Kapat", command=win.destroy, bg="#1e293b", fg="#94a3b8", relief="flat", padx=12, pady=5).pack(side="left", padx=5)

    def open_spotlight():
        sp = tk.Toplevel(root)
        sp.overrideredirect(True)
        sp.attributes("-topmost", True)
        sp.configure(bg="#0f172a", highlightbackground="#38bdf8", highlightthickness=2)
        sw, sh = 560, 56
        sx = (sp.winfo_screenwidth() - sw) // 2
        sy = int(sp.winfo_screenheight() * 0.28)
        sp.geometry(f"{sw}x{sh}+{sx}+{sy}")
        se = tk.Entry(sp, bg="#0f172a", fg="#f8fafc", insertbackground="#38bdf8", font=("Segoe UI", 14), relief="flat")
        se.pack(fill="both", expand=True, padx=14, pady=10)
        se.focus_force()

        def _submit(ev=None):
            q = se.get().strip()
            sp.destroy()
            if q:
                run_prompt(q)

        se.bind("<Return>", _submit)
        se.bind("<Escape>", lambda e: sp.destroy())
        sp.bind("<FocusOut>", lambda e: sp.destroy())

    def on_pick_file():
        fp = filedialog.askopenfilename(title="Analiz Edilecek Dosyayı Seç", filetypes=[("Desteklenen", "*.pdf *.txt *.py *.md *.png *.jpg *.jpeg *.webp"), ("Tümü", "*.*")])
        if not fp:
            return
        append_markdown("Sen", f"[Dosya Seçildi: {os.path.basename(fp)}]")

        def _fwork():
            try:
                res = analyze_local_file(fp)
            except Exception as ex:
                res = f"Dosya analiz hatası: {ex}"
            memory.add_message("user", f"[Dosya: {os.path.basename(fp)}]")
            memory.add_message("model", res)
            root.after(0, lambda r=res: append_markdown(ASSISTANT_NAME, r))
            if get_state("comm_mode") == "text_voice" and not get_state("silent_mode"):
                speak(res)

        threading.Thread(target=_fwork, daemon=True).start()

    def on_clipboard_assist():
        clip = read_os_clipboard()
        if not clip:
            return append_markdown("Sistem", "Pano boş.")
        if clip.startswith(("http://", "https://")):
            run_prompt(f"/link_ozet {clip}")
        elif any(k in clip for k in ("Traceback", "Error:", "Exception", "def ", "class ")):
            run_prompt("/kod_analiz")
        else:
            run_prompt(f"Şu pano metnini kısaca açıkla veya Türkçeye çevir:\n{clip[:1800]}")

    def on_search_in_chat(ev=None):
        q = simpledialog.askstring("Sohbette Ara", "Aranacak kelime:", parent=root)
        chat.tag_remove("search_hit", "1.0", "end")
        if not q:
            return
        idx, first_idx = "1.0", None
        while True:
            idx = chat.search(q, idx, nocase=True, stopindex="end")
            if not idx:
                break
            first_idx = first_idx or idx
            end_idx = f"{idx}+{len(q)}c"
            chat.tag_add("search_hit", idx, end_idx)
            idx = end_idx
        if first_idx:
            chat.see(first_idx)

    def switch_mode(m: str):
        if m == "live":
            msg = live_mgr.start()
        else:
            if get_state("live_active"):
                live_mgr.stop()
            set_state("comm_mode", m)
            set_state("voice_enabled", m == "text_voice" and not bool(get_state("silent_mode")))
            save_settings_atomic()
            warn = " (Uyarı: Sessiz mod açık — ses duymak için 'Sessiz' düğmesini kapat.)" if (m == "text_voice" and get_state("silent_mode")) else ""
            msg = f"Mod: {'Mesaj -> Ses' if m == 'text_voice' else 'Mesaj -> Mesaj'}{warn}"
        append_markdown("Sistem", msg)

    def toggle_silent():
        sm = not bool(get_state("silent_mode"))
        set_state("silent_mode", sm)
        set_state("voice_enabled", get_state("comm_mode") == "text_voice" and not sm)
        save_settings_atomic()
        txt_msg = "Sessiz mod açık." if sm else "Sessiz mod kapalı."
        root.after(0, lambda m=txt_msg: append_markdown("Sistem", m))

    btn_cfg = {"bg": "#1e293b", "fg": "#e2e8f0", "relief": "flat", "padx": 5, "pady": 4, "font": ("Segoe UI", 8, "bold"), "cursor": "hand2"}
    tk.Button(top, text="Mesaj", command=lambda: switch_mode("text_text"), **btn_cfg).pack(side="left", padx=2)
    tk.Button(top, text="Sesli", command=lambda: switch_mode("text_voice"), **btn_cfg).pack(side="left", padx=2)
    tk.Button(top, text="Live", command=lambda: switch_mode("live"), bg="#065f46", fg="#ecfdf5", relief="flat", padx=6, pady=4, font=("Segoe UI", 8, "bold")).pack(side="left", padx=2)
    tk.Button(top, text="Sessiz", command=toggle_silent, **btn_cfg).pack(side="left", padx=2)
    tk.Button(top, text="Sustur", command=lambda: set_state("interrupt_speech", True), bg="#7f1d1d", fg="#fecaca", relief="flat", padx=6, pady=4, font=("Segoe UI", 8, "bold")).pack(side="left", padx=2)
    tk.Button(top, text="Pano✨", command=on_clipboard_assist, **btn_cfg).pack(side="left", padx=2)
    tk.Button(top, text="Dosya", command=on_pick_file, **btn_cfg).pack(side="left", padx=2)
    tk.Button(top, text="⏯", command=lambda: send_media_key("play_pause"), **btn_cfg).pack(side="left", padx=1)
    tk.Button(top, text="⏭", command=lambda: send_media_key("next"), **btn_cfg).pack(side="left", padx=1)
    tk.Button(top, text="QR", command=open_qr_modal, bg="#1e293b", fg="#38bdf8", relief="flat", padx=5, pady=4, font=("Segoe UI", 8, "bold")).pack(side="left", padx=2)
    tk.Button(top, text="Ayarlar", command=open_settings_modal, bg="#1e293b", fg="#38bdf8", relief="flat", padx=5, pady=4, font=("Segoe UI", 8, "bold")).pack(side="left", padx=2)
    tk.Button(top, text="Komuta", command=lambda: webbrowser.open(f"http://127.0.0.1:{HTTP_PORT}/command"), bg="#1e293b", fg="#38bdf8", relief="flat", padx=5, pady=4, font=("Segoe UI", 8, "bold")).pack(side="left", padx=2)

    all_voices = list(VOICE_OPTIONS_TR.keys()) + list(VOICE_OPTIONS_EN.keys())
    tr_rev_init = {v: k for k, v in VOICE_OPTIONS_TR.items()}
    voice_var = tk.StringVar(value=tr_rev_init.get(get_state("voice_tr") or VOICE_TR, all_voices[0]))
    vm = tk.OptionMenu(top, voice_var, *all_voices, command=lambda v: append_markdown("Sistem", set_voice_by_name(v)))
    vm.configure(bg="#1e293b", fg="#38bdf8", highlightthickness=0, relief="flat", font=("Segoe UI", 8, "bold"))
    vm.pack(side="left", padx=2)

    session_var = tk.StringVar(value="Aktif Sohbet")
    session_map: Dict[str, int] = {}

    def on_session_select(choice: str):
        sid = session_map.get(choice)
        if sid and sid != memory.current_session_id:
            memory.switch_session(sid)
            chat.delete("1.0", "end")
            _, msgs = memory.get_context_messages(limit=40)
            for m in msgs:
                append_markdown("Sen" if m["role"] == "user" else ASSISTANT_NAME, m["text"])

    sm_menu = tk.OptionMenu(top, session_var, "Aktif Sohbet", command=on_session_select)
    sm_menu.configure(bg="#1e293b", fg="#cbd5e1", highlightthickness=0, relief="flat", font=("Segoe UI", 8, "bold"))
    sm_menu.pack(side="left", padx=2)

    def refresh_session_dropdown():
        menu = sm_menu["menu"]
        menu.delete(0, "end")
        session_map.clear()
        pin_icon = "\U0001f4cc "
        for s in memory.list_sessions(limit=25):
            lbl = f"{pin_icon if s['pinned'] else ''}[{s['group']}] #{s['id']} {s['title'][:14]}"
            session_map[lbl] = s["id"]
            menu.add_command(label=lbl, command=lambda v=lbl: (session_var.set(v), on_session_select(v)))
            if s["active"]:
                session_var.set(lbl)

    tk.Button(top, text="+ Yeni", command=lambda: (memory.create_session(), chat.delete("1.0", "end"), refresh_session_dropdown()), **btn_cfg).pack(side="left", padx=2)

    chat.pack(fill="both", expand=True, padx=10, pady=(8, 4))

    ac_list = tk.Listbox(root, height=5, bg="#0f172a", fg="#38bdf8", selectbackground="#0284c7", relief="flat", font=("Consolas", 9))

    bottom = tk.Frame(root, bg="#0b1120", padx=10, pady=8)
    bottom.pack(fill="x")
    cmd_hist: List[str] = []
    hist_idx = [-1]
    ent = tk.Entry(bottom, bg="#1e293b", fg="#ffffff", insertbackground="#38bdf8", font=("Segoe UI", 10), relief="flat")
    ent.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
    ent.focus_set()

    def _hide_ac():
        if ac_list.winfo_ismapped():
            ac_list.pack_forget()

    def _update_ac(ev=None):
        val = ent.get()
        if not val.startswith("/") or " " in val:
            _hide_ac()
            return
        q = val[1:].lower()
        hits = [c for c in get_all_commands_with_plugins() if q in c.lower()][:8]
        if not hits:
            _hide_ac()
            return
        ac_list.delete(0, "end")
        for h in hits:
            ac_list.insert("end", "/" + h)
        if not ac_list.winfo_ismapped():
            ac_list.pack(fill="x", padx=10, before=bottom)

    def _pick_ac(ev=None):
        sel = ac_list.curselection()
        if sel:
            chosen = ac_list.get(sel[0])
        elif ac_list.size() > 0:
            chosen = ac_list.get(0)
        else:
            return
        ent.delete(0, "end")
        ent.insert(0, chosen + " ")
        _hide_ac()
        return "break"

    ac_list.bind("<ButtonRelease-1>", _pick_ac)

    def run_prompt(q: str):
        cmd_hist.append(q)
        hist_idx[0] = len(cmd_hist)
        append_markdown("Sen", q)

        streamed_started = [False]

        def _on_chunk(chunk_txt: str):
            def _ui():
                if not streamed_started[0]:
                    streamed_started[0] = True
                    chat.insert("end", f"{ASSISTANT_NAME}: ", "bold")
                chat.insert("end", chunk_txt)
                chat.see("end")
            root.after(0, _ui)

        def _work():
            want_tts = (get_state("comm_mode") == "text_voice") and (not get_state("silent_mode"))
            try:
                ans = process_user_message(q, memory, suite, live_mgr, tools, on_chunk=_on_chunk, stream_tts=want_tts)
            except Exception as ex:
                ans = f"Beklenmeyen hata: {ex}"

            def _finish():
                if streamed_started[0]:
                    chat.insert("end", "\n\n")
                    chat.see("end")
                else:
                    append_markdown(ASSISTANT_NAME, ans)
                refresh_session_dropdown()

            root.after(0, _finish)
            if want_tts and ans and not streamed_started[0]:
                speak(ans)

        threading.Thread(target=_work, daemon=True).start()

    def on_send(ev=None):
        q = ent.get().strip()
        if not q:
            return
        ent.delete(0, "end")
        _hide_ac()
        run_prompt(q)

    def on_hist(delta: int):
        if not cmd_hist:
            return
        hist_idx[0] = max(0, min(len(cmd_hist) - 1, hist_idx[0] + delta))
        ent.delete(0, "end")
        ent.insert(0, cmd_hist[hist_idx[0]])

    ent.bind("<Return>", on_send)
    ent.bind("<KeyRelease>", _update_ac)
    ent.bind("<Tab>", _pick_ac)
    ent.bind("<Up>", lambda e: on_hist(-1))
    ent.bind("<Down>", lambda e: on_hist(1))
    root.bind("<Control-f>", on_search_in_chat)
    root.bind("<Control-F>", on_search_in_chat)
    tk.Button(bottom, text="Gönder", command=on_send, bg="#0284c7", fg="#fff", relief="flat", padx=14, pady=5, font=("Segoe UI", 9, "bold")).pack(side="right")

    refresh_session_dropdown()
    append_markdown("Sistem", f"Mobil Panel: http://{get_local_ip()}:{HTTP_PORT} | Spotlight: Alt+Space | Öne Getir: Ctrl+Shift+J")

    last_seq, last_topmost = [-1], [bool(get_state("always_on_top"))]
    last_focus_req = [int(get_state("focus_window_req") or 0)]
    last_spot_req = [int(get_state("spotlight_req") or 0)]

    def poll_ui():
        if not get_state("running"):
            root.destroy()
            return
        f_req = int(get_state("focus_window_req") or 0)
        if f_req != last_focus_req[0]:
            last_focus_req[0] = f_req
            try:
                root.deiconify()
                root.lift()
                root.focus_force()
                ent.focus_set()
            except Exception:
                pass
        s_req = int(get_state("spotlight_req") or 0)
        if s_req != last_spot_req[0]:
            last_spot_req[0] = s_req
            open_spotlight()
        top_now = bool(get_state("always_on_top"))
        if top_now != last_topmost[0]:
            last_topmost[0] = top_now
            try:
                root.attributes("-topmost", top_now)
            except Exception:
                pass
        for al in pop_ui_alerts():
            append_markdown("Sistem", al)
        cur_seq = get_state("session_seq")
        if cur_seq != last_seq[0]:
            last_seq[0] = cur_seq
            refresh_session_dropdown()
        dnd_s = " | DND" if settings.dnd_active else ""
        sl = " | SESSİZ" if get_state("silent_mode") else ""
        status_var.set(f"{str(get_state('comm_mode')).upper()}{sl}{dnd_s} | {get_state('voice_profile')} | {get_state('active_model')}")
        root.after(450, poll_ui)

    tray_icon_ref = [None]
    tray_active = bool(ENABLE_TRAY_MODE and HAS_PYSTRAY and HAS_PIL)
    if tray_active:
        try:
            img = Image.new("RGB", (64, 64), (9, 13, 22))
            drw = ImageDraw.Draw(img)
            drw.rounded_rectangle([10, 20, 26, 44], radius=6, fill=(0, 235, 255))
            drw.rounded_rectangle([38, 20, 54, 44], radius=6, fill=(0, 235, 255))
            menu = pystray.Menu(
                pystray.MenuItem("Göster (Ctrl+Shift+J)", lambda i, it: set_state("focus_window_req", int(get_state("focus_window_req") or 0) + 1), default=True),
                pystray.MenuItem("Spotlight (Alt+Space)", lambda i, it: set_state("spotlight_req", int(get_state("spotlight_req") or 0) + 1)),
                pystray.MenuItem("Komuta Merkezi", lambda i, it: webbrowser.open(f"http://127.0.0.1:{HTTP_PORT}/command")),
                pystray.MenuItem("Sessiz Mod Aç/Kapa", lambda i, it: toggle_silent()),
                pystray.MenuItem("Tamamen Kapat", lambda i, it: (set_state("running", False), i.stop())),
            )
            ic = pystray.Icon("JarvisRobotCore", img, f"{ASSISTANT_NAME} {APP_VERSION}", menu)
            tray_icon_ref[0] = ic
            threading.Thread(target=ic.run, daemon=True, name="tray").start()
        except Exception as e:
            log_event(f"Sistem tepsisi başlatılamadı: {e}")

    root.protocol("WM_DELETE_WINDOW", lambda: root.withdraw() if (tray_active and tray_icon_ref[0]) else set_state("running", False))
    if "--tray" in sys.argv and tray_active:
        root.withdraw()

    root.after(450, poll_ui)
    try:
        root.mainloop()
    finally:
        if tray_icon_ref[0]:
            try:
                tray_icon_ref[0].stop()
            except Exception:
                pass
