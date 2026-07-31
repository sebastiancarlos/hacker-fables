/* audio-player.js — Self-contained audio player for hacker-press.
 *
 * Injects the player UI, styles, and loads audio-map.js dynamically.
 * The entire audio system can be replaced by overriding this single file.
 */

(function () {
  function init() {
    const map = window.__audioMap;
    if (!map) return;

    // Inject player HTML
    const ui = document.createElement("div");
    ui.id = "audio-player";
    ui.style.cssText = `
      display: none;
      position: fixed;
      bottom: 0;
      left: 0;
      right: 0;
      background: #111;
      border-top: 1px solid #333;
      padding: 10px 20px;
      z-index: 9999;
      font-family: monospace;
      font-size: 13px;
      color: #ccc;`;
    ui.innerHTML = `
      <div style="max-width:800px;margin:0 auto;">
        <div id="audio-progress-wrap" style="position:relative;height:6px;background:#333;border-radius:3px;cursor:pointer;margin-bottom:8px;">
          <div id="audio-progress" style="height:100%;background:mediumseagreen;border-radius:3px;width:0%;pointer-events:none;"></div>
        </div>
        <div style="display:flex;align-items:center;gap:12px;justify-content:center;">
          <button id="audio-prev-btn" style="background:none;border:none;color:#ccc;cursor:pointer;font-size:16px;" title="Previous utterance">&#9198;</button>
          <button id="audio-play-btn" style="background:none;border:none;color:#ccc;cursor:pointer;font-size:18px;">&#9654;</button>
          <button id="audio-next-btn" style="background:none;border:none;color:#ccc;cursor:pointer;font-size:16px;" title="Next utterance">&#9197;</button>
          <span id="audio-time" style="min-width:90px;text-align:center;">0:00 / 0:00</span>
          <button id="audio-rate-btn" style="background:none;border:1px solid #555;color:#ccc;cursor:pointer;font-size:12px;font-family:monospace;padding:2px 6px;min-width:5em;text-align:center;border-radius:3px;" title="Playback speed">1&#215;</button>
        </div>
      </div>
      <audio id="book-audio" preload="none"></audio>`;
    document.body.appendChild(ui);

    // Inject styles
    const style = document.createElement("style");
    style.textContent = `:root{--audio-active-color:mediumseagreen}
[data-utterance-id]{transition:background .15s,border-color .15s;border-left:3px solid transparent;padding-left:8px;margin-left:-11px}
[data-utterance-id]:hover{background:rgba(255,255,255,.04);cursor:pointer}
[data-utterance-id].active{background:color-mix(in srgb,var(--audio-active-color) 10%,transparent);border-left-color:var(--audio-active-color)}`;
    document.head.appendChild(style);

    // Derive MP3 filename from page URL
    const pageName = location.pathname.split("/").pop().replace(/\.html$/, "");
    const audio = document.getElementById("book-audio");
    audio.src = "./" + pageName + ".mp3";
    ui.style.display = "flex";

    const btn = document.getElementById("audio-play-btn");
    const prevBtn = document.getElementById("audio-prev-btn");
    const nextBtn = document.getElementById("audio-next-btn");
    const timeEl = document.getElementById("audio-time");
    const progressWrap = document.getElementById("audio-progress-wrap");
    const progressFill = document.getElementById("audio-progress");

    const DEBUG = false;
    const log = DEBUG ? (...a) => console.log(`[${performance.now().toFixed(0)}ms]`, ...a) : () => {};

    const ids = Object.keys(map);
    let activeId = null;
    log("init", ids.length, "utterances", "map ids:", ids.join(","));

    const fmt = s => {
      const h = Math.floor(s / 3600);
      const m = Math.floor((s % 3600) / 60);
      const sec = Math.floor(s % 60);
      return h > 0
        ? `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}`
        : `${m}:${String(sec).padStart(2, "0")}`;
    };

    const duration = () => {
      const last = ids[ids.length - 1];
      return last ? map[last].end : 0;
    };

    const pct = id => {
      const d = duration();
      if (!d) return 0;
      return ((map[id].end - map[id].start) / d) * 100;
    };

    timeEl.textContent = `0:00 / ${fmt(duration())}`;

    const SECTION_COLORS = {
      "chapter-2-8": "blueviolet",
    };
    const colorForSection = id => {
      if (SECTION_COLORS[id]) return SECTION_COLORS[id];
      if (id === "part-3" || (id.startsWith("chapter-3-") && id !== "chapter-3-7")) return "tomato";
      return "mediumseagreen";
    };
    const sectionColor = el => {
      const sec = el.closest && el.closest("section[id]");
      return sec ? colorForSection(sec.id) : "mediumseagreen";
    };

    const highlight = id => {
      if (id === activeId) return;
      if (activeId) {
        const old = document.querySelector(`[data-utterance-id="${activeId}"]`);
        if (old) old.classList.remove("active");
      }
      const el = document.querySelector(`[data-utterance-id="${id}"]`);
      if (el) {
        el.classList.add("active");
        const color = sectionColor(el);
        document.documentElement.style.setProperty("--audio-active-color", color);
        progressFill.style.background = color;
        const r = el.getBoundingClientRect();
        if (r.top < window.innerHeight * 0.2 || r.bottom > window.innerHeight * 0.8)
          el.scrollIntoView({ behavior: "smooth", block: "center" });
      }
      activeId = id;
      log("highlight", id, `text="${el ? el.textContent.slice(0, 60) : "?"}"`);
    };

    const findCurrent = ct => {
      for (const id of ids) {
        if (ct >= map[id].start && ct < map[id].end) return id;
      }
      return null;
    };

    const seekTo = id => {
      if (!map[id]) { log("seekTo SKIP unknown id", id); return; }
      const prevCt = audio.currentTime;
      const target = map[id].start;
      log("seekTo", id, `target=${target.toFixed(3)}s`, `prevCt=${prevCt.toFixed(3)}s`, `wasPlaying=${!audio.paused}`);
      highlight(id);
      audio.currentTime = target;
      log("seekTo SET currentTime=", audio.currentTime.toFixed(3), "seeking=", audio.seeking);
    };

    const seekRelative = dir => {
      let idx = -1;
      if (activeId) {
        idx = ids.indexOf(activeId);
      }
      log("seekRelative", dir > 0 ? "NEXT" : "PREV", `activeId=${activeId}`, `idx=${idx}`);
      if (idx === -1) idx = dir < 0 ? ids.length - 1 : 0;
      else idx = Math.max(0, Math.min(ids.length - 1, idx + dir));
      const targetId = ids[idx];
      log("seekRelative ->", targetId, `text="${document.querySelector(`[data-utterance-id="${targetId}"]`)?.textContent.slice(0, 60) || "?"}"`);
      seekTo(targetId);
    };

    // Build progress bar segments
    ids.forEach(id => {
      const seg = document.createElement("div");
      const p = pct(id);
      seg.style.cssText = `display:inline-block;height:100%;width:${p}%;opacity:0.2;box-sizing:border-box;border-right:1px solid #555;`;
      progressFill.appendChild(seg);
    });

    // Play / pause
    btn.addEventListener("click", () => {
      log("play/pause clicked", "paused=", audio.paused, "ct=", audio.currentTime.toFixed(3));
      audio.paused ? audio.play() : audio.pause();
    });
    audio.addEventListener("play", () => { btn.innerHTML = "&#9646;&#9646;"; log("audio event: play", "ct=", audio.currentTime.toFixed(3)); });
    audio.addEventListener("pause", () => { btn.innerHTML = "&#9654;"; log("audio event: pause", "ct=", audio.currentTime.toFixed(3)); });

    // Playback rate
    const rateBtn = document.getElementById("audio-rate-btn");
    if (rateBtn) {
      const rates = [0.5, 0.75, 1, 1.25, 1.5, 2];
      let rateIdx = 2;
      rateBtn.addEventListener("click", () => {
        rateIdx = (rateIdx + 1) % rates.length;
        audio.playbackRate = rates[rateIdx];
        rateBtn.textContent = rates[rateIdx] + "\u00d7";
        log("rate changed", audio.playbackRate);
      });
    }

    // Prev / next
    prevBtn.addEventListener("click", () => { seekRelative(-1); audio.play(); });
    nextBtn.addEventListener("click", () => { seekRelative(1); audio.play(); });

    // Click to seek on paragraphs
    document.querySelectorAll("[data-utterance-id]").forEach(el => {
      el.addEventListener("click", e => {
        if (e.target.tagName === "A") return;
        const id = el.getAttribute("data-utterance-id");
        log("click on", id, `text="${el.textContent.slice(0, 60)}"`, `e.target=${e.target.tagName}`);
        seekTo(id);
        audio.play();
      });
    });

    // Progress bar click / drag
    const seekFromEvent = e => {
      const rect = progressWrap.getBoundingClientRect();
      const frac = Math.max(0, Math.min(1, (e.clientX - rect.left) / rect.width));
      const d = duration();
      const ct = frac * d;
      const id = findCurrent(ct);
      log("progress click", `frac=${frac.toFixed(3)}`, `ct=${ct.toFixed(3)}`, `foundId=${id}`);
      audio.currentTime = ct;
      if (id) highlight(id);
    };

    progressWrap.addEventListener("mousedown", e => {
      seekFromEvent(e);
      const onMove = ev => seekFromEvent(ev);
      const onUp = () => { document.removeEventListener("mousemove", onMove); document.removeEventListener("mouseup", onUp); };
      document.addEventListener("mousemove", onMove);
      document.addEventListener("mouseup", onUp);
    });

    // Audio element events
    audio.addEventListener("seeking", () => { log("audio event: seeking", "ct=", audio.currentTime.toFixed(3)); });
    audio.addEventListener("seeked", () => { log("audio event: seeked", "ct=", audio.currentTime.toFixed(3), "seeking=", audio.seeking); });
    audio.addEventListener("canplay", () => { log("audio event: canplay", "duration=", audio.duration); });
    audio.addEventListener("loadedmetadata", () => { log("audio event: loadedmetadata", "duration=", audio.duration); });

    // Timeupdate
    audio.addEventListener("timeupdate", () => {
      const ct = audio.currentTime;
      const d = audio.duration || 0;
      const id = findCurrent(ct);
      timeEl.textContent = `${fmt(ct)} / ${fmt(d)}`;
      progressFill.style.width = d ? `${(ct / d) * 100}%` : "0%";
      if (!audio.seeking) {
        if (id) highlight(id);
      } else {
        log("timeupdate SKIP (seeking)", "ct=", ct.toFixed(3), "foundId=", id);
      }
    });
  }

  // Load audio-map.js dynamically, then init
  function loadAudioMap() {
    if (window.__audioMap) { init(); return; }
    const s = document.createElement("script");
    s.src = "./assets/audio-map.js";
    s.onload = init;
    document.head.appendChild(s);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", loadAudioMap);
  } else {
    loadAudioMap();
  }
})();
