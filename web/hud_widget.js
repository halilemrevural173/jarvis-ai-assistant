// web/hud_widget.js — Hafif Jarvis HUD Durum Halkası (idle | listening | thinking | speaking)
export class JarvisHudRing {
  constructor({ parent = document.body, size = 64 } = {}) {
    this.size = size;
    this.state = "idle";
    this.el = document.createElement("div");
    this.el.id = "jarvis-hud-ring";
    this.el.style.cssText = [
      "position:fixed", "left:16px", "bottom:74px",
      `width:${size}px`, `height:${size}px`,
      "border-radius:999px", "display:flex",
      "align-items:center", "justify-content:center",
      "background:rgba(9,13,22,0.82)",
      "border:2px solid rgba(0,235,255,0.35)",
      "color:#00ebff", "font-size:10px", "font-weight:700",
      "letter-spacing:0.4px", "z-index:9998",
      "box-shadow:0 0 18px rgba(0,235,255,0.18)",
      "transition:transform 180ms ease,border-color 180ms ease,box-shadow 180ms ease",
      "pointer-events:none", "user-select:none",
    ].join(";");
    this.el.textContent = "HAZIR";
    parent.appendChild(this.el);
  }

  setState(state) {
    const map = {
      idle:      { label: "HAZIR",    color: "#00ebff", glow: "rgba(0,235,255,0.20)", scale: "1" },
      listening: { label: "DİNLİYOR", color: "#22c55e", glow: "rgba(34,197,94,0.45)", scale: "1.08" },
      thinking:  { label: "DÜŞÜNÜYOR", color: "#f59e0b", glow: "rgba(245,158,11,0.42)", scale: "1.04" },
      speaking:  { label: "KONUŞUYOR", color: "#38bdf8", glow: "rgba(56,189,248,0.50)", scale: "1.10" },
    };
    const s = map[state] || map.idle;
    this.state = state;
    this.el.textContent = s.label;
    this.el.style.borderColor = s.color;
    this.el.style.color = s.color;
    this.el.style.boxShadow = `0 0 22px ${s.glow}`;
    this.el.style.transform = `scale(${s.scale})`;
  }
}
