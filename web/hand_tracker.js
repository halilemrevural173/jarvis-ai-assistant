// web/hand_tracker.js — Robot Core v35.10 (Aşama 4: Onay Halkalı El Hareketleri)
export class HandGestureController {
  constructor({
    onAction,
    onStatus,
    onProgress,
    fps = 12,
    scrollScale = 900,
    enableOverlay = true,
    holdMs = {
      estop: 700,
      scene_work: 1000,
      news_brief: 900,
    },
  } = {}) {
    this.onAction = onAction;
    this.onStatus = onStatus;
    this.onProgress = onProgress;
    this.fps = fps;
    this.scrollScale = scrollScale;
    this.enableOverlay = enableOverlay;
    this.holdMs = {
      estop: holdMs.estop ?? 700,
      scene_work: holdMs.scene_work ?? 1000,
      news_brief: holdMs.news_brief ?? 900,
    };

    this.running = false;
    this.stream = null;
    this.video = null;
    this.landmarker = null;
    this.rafId = null;
    this.lastFrameTime = 0;
    this.lastGestureTime = 0;
    this.prevY = null;
    this.smoothY = null;
    this.prevX = null;

    // Onay halkası durumu
    this.pendingGesture = null;
    this.pendingStartMs = 0;
    this.ringEl = null;
    this.ringCircleEl = null;
    this.ringLabelEl = null;
    this.ringCircumference = 2 * Math.PI * 30;
  }

  _ensureRingOverlay() {
    if (!this.enableOverlay || this.ringEl || typeof document === "undefined") return;

    const wrap = document.createElement("div");
    wrap.id = "jarvis-gesture-ring";
    wrap.style.cssText = [
      "position:fixed",
      "right:20px",
      "bottom:84px",
      "width:84px",
      "height:84px",
      "display:none",
      "align-items:center",
      "justify-content:center",
      "flex-direction:column",
      "background:rgba(9,13,22,0.88)",
      "border:1px solid rgba(0,235,255,0.35)",
      "border-radius:999px",
      "box-shadow:0 8px 24px rgba(0,0,0,0.45)",
      "z-index:9999",
      "pointer-events:none",
      "transition:opacity 120ms ease",
      "font-family:system-ui,-apple-system,sans-serif",
    ].join(";");

    const svgNS = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("width", "72");
    svg.setAttribute("height", "72");
    svg.setAttribute("viewBox", "0 0 72 72");
    svg.style.transform = "rotate(-90deg)";

    const bgCircle = document.createElementNS(svgNS, "circle");
    bgCircle.setAttribute("cx", "36");
    bgCircle.setAttribute("cy", "36");
    bgCircle.setAttribute("r", "30");
    bgCircle.setAttribute("fill", "none");
    bgCircle.setAttribute("stroke", "rgba(148,163,184,0.22)");
    bgCircle.setAttribute("stroke-width", "5");

    const fgCircle = document.createElementNS(svgNS, "circle");
    fgCircle.setAttribute("cx", "36");
    fgCircle.setAttribute("cy", "36");
    fgCircle.setAttribute("r", "30");
    fgCircle.setAttribute("fill", "none");
    fgCircle.setAttribute("stroke", "#00ebff");
    fgCircle.setAttribute("stroke-width", "5");
    fgCircle.setAttribute("stroke-linecap", "round");
    fgCircle.setAttribute("stroke-dasharray", String(this.ringCircumference));
    fgCircle.setAttribute("stroke-dashoffset", String(this.ringCircumference));

    svg.appendChild(bgCircle);
    svg.appendChild(fgCircle);

    const lbl = document.createElement("div");
    lbl.style.cssText = [
      "position:absolute",
      "font-size:10px",
      "font-weight:700",
      "color:#e2e8f0",
      "text-align:center",
      "line-height:1.1",
      "max-width:52px",
    ].join(";");

    wrap.appendChild(svg);
    wrap.appendChild(lbl);
    document.body.appendChild(wrap);

    this.ringEl = wrap;
    this.ringCircleEl = fgCircle;
    this.ringLabelEl = lbl;
  }

  _updateRing(gesture, label, progress, color = "#00ebff", confirmed = false) {
    this.onProgress?.({ gesture, label, progress, confirmed });
    if (!this.enableOverlay) return;
    this._ensureRingOverlay();
    if (!this.ringEl || !this.ringCircleEl || !this.ringLabelEl) return;

    const clamped = Math.max(0, Math.min(1, progress));
    this.ringEl.style.display = "flex";
    this.ringEl.style.opacity = "1";
    this.ringCircleEl.setAttribute("stroke", confirmed ? "#22c55e" : color);
    this.ringCircleEl.setAttribute(
      "stroke-dashoffset",
      String(this.ringCircumference * (1 - clamped))
    );
    this.ringLabelEl.textContent = label;
  }

  _resetPendingGesture() {
    if (this.pendingGesture !== null) {
      this.pendingGesture = null;
      this.pendingStartMs = 0;
      this.onProgress?.({ gesture: null, label: "", progress: 0, confirmed: false });
    }
    if (this.ringEl) {
      this.ringEl.style.display = "none";
      this.ringEl.style.opacity = "0";
    }
  }

  _handleHoldGesture(now, gestureType, label, color = "#00ebff") {
    const requiredMs = this.holdMs[gestureType] ?? 900;
    if (this.pendingGesture !== gestureType) {
      this.pendingGesture = gestureType;
      this.pendingStartMs = now;
      this._updateRing(gestureType, label, 0.05, color, false);
      return;
    }

    const elapsed = now - this.pendingStartMs;
    const progress = Math.min(1, elapsed / requiredMs);
    if (progress < 1) {
      this._updateRing(gestureType, label, progress, color, false);
      return;
    }

    // Onay tamamlandı!
    this._updateRing(gestureType, "OK", 1, "#22c55e", true);
    this.onAction?.({ type: gestureType });
    this.lastGestureTime = now;
    this.pendingGesture = null;
    this.pendingStartMs = 0;

    setTimeout(() => {
      if (this.pendingGesture === null && this.ringEl) {
        this.ringEl.style.display = "none";
      }
    }, 260);
  }

  async start(handLandmarkerFactory) {
    if (this.running) return;
    this.onStatus?.("Kamera açılıyor...");

    this.stream = await navigator.mediaDevices.getUserMedia({
      video: {
        width: 320,
        height: 240,
        facingMode: "user",
        frameRate: { ideal: this.fps, max: 15 },
      },
      audio: false,
    });

    this.video = document.createElement("video");
    this.video.srcObject = this.stream;
    this.video.muted = true;
    this.video.playsInline = true;
    await this.video.play();

    this.landmarker = await handLandmarkerFactory();
    this.running = true;
    this.prevY = null;
    this.smoothY = null;
    this.prevX = null;
    this._resetPendingGesture();
    this.onStatus?.("El Takibi Aktif (Onay Halkalı)");

    const loop = (now) => {
      if (!this.running) return;
      if (document.hidden) {
        this.rafId = requestAnimationFrame(loop);
        return;
      }

      const minInterval = 1000 / this.fps;
      if (now - this.lastFrameTime >= minInterval) {
        this.lastFrameTime = now;
        this._processFrame(now);
      }
      this.rafId = requestAnimationFrame(loop);
    };
    this.rafId = requestAnimationFrame(loop);
  }

  _processFrame(now) {
    if (!this.video || this.video.readyState < 2 || !this.landmarker) return;
    const res = this.landmarker.detectForVideo(this.video, now);
    const lm = res?.landmarks?.[0];
    if (!lm || lm.length < 21) {
      this.prevY = null;
      this.prevX = null;
      this._resetPendingGesture();
      return;
    }

    const fingers = this._countExtendedFingers(lm);
    const indexTip = lm[8];
    const middleMcp = lm[9];

    // 1 parmak: Akıcı kaydırma (onay halkası gerekmez)
    if (fingers === 1) {
      this._resetPendingGesture();
      const rawY = indexTip.y;
      this.smoothY = this.smoothY === null ? rawY : this.smoothY * 0.7 + rawY * 0.3;
      if (this.prevY !== null) {
        const dy = this.smoothY - this.prevY;
        if (Math.abs(dy) > 0.025 && now - this.lastGestureTime > 70) {
          const deltaPx = Math.round(dy * this.scrollScale);
          window.scrollBy({ top: deltaPx, behavior: "auto" });
          this.onAction?.({ type: "scroll", deltaPx });
          this.lastGestureTime = now;
        }
      }
      this.prevY = this.smoothY;
      this.prevX = null;
      return;
    }

    this.prevY = null;

    // 2 parmak: Sağa/sola kaydırma (sunum)
    if (fingers === 2) {
      this._resetPendingGesture();
      const rawX = middleMcp.x;
      if (this.prevX !== null && now - this.lastGestureTime > 900) {
        const dx = rawX - this.prevX;
        if (dx > 0.14) {
          this.onAction?.({ type: "slide_prev" });
          this.lastGestureTime = now;
        } else if (dx < -0.14) {
          this.onAction?.({ type: "slide_next" });
          this.lastGestureTime = now;
        }
      }
      this.prevX = rawX;
      return;
    }

    this.prevX = null;

    // Cooldown içindeyse onay halkasını sıfırla
    if (now - this.lastGestureTime <= 1200) {
      this._resetPendingGesture();
      return;
    }

    // Onay halkalı kritik hareketler
    if (fingers >= 5) {
      this._handleHoldGesture(now, "estop", "Sustur", "#f43f5e");
    } else if (fingers === 0) {
      this._handleHoldGesture(now, "scene_work", "Çalışma", "#00ebff");
    } else if (fingers === 3) {
      this._handleHoldGesture(now, "news_brief", "Haberler", "#f59e0b");
    } else {
      this._resetPendingGesture();
    }
  }

  _countExtendedFingers(lm) {
    let count = 0;
    const tips = [8, 12, 16, 20];
    const pips = [6, 10, 14, 18];
    for (let i = 0; i < 4; i++) {
      if (lm[tips[i]].y < lm[pips[i]].y - 0.03) count++;
    }
    if (Math.abs(lm[4].x - lm[2].x) > 0.05) count++;
    return count;
  }

  stop() {
    this.running = false;
    if (this.rafId) cancelAnimationFrame(this.rafId);
    this.rafId = null;
    if (this.stream) {
      this.stream.getTracks().forEach((t) => t.stop());
      this.stream = null;
    }
    if (this.video) {
      this.video.srcObject = null;
      this.video = null;
    }
    this.landmarker?.close?.();
    this.landmarker = null;
    this._resetPendingGesture();
    this.onStatus?.("Kapalı");
  }
}
