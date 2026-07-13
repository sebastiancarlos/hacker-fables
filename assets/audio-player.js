document.addEventListener("DOMContentLoaded", () => {
  const ui = document.getElementById("audio-player");
  const audio = document.getElementById("book-audio");
  const btn = document.getElementById("audio-play-btn");
  const prevBtn = document.getElementById("audio-prev-btn");
  const nextBtn = document.getElementById("audio-next-btn");
  const timeEl = document.getElementById("audio-time");
  const progressWrap = document.getElementById("audio-progress-wrap");
  const progressFill = document.getElementById("audio-progress");
  const map = window.__audioMap;
  if (!map) return;

  const DEBUG = false;
  const log = DEBUG ? (...a) => console.log(`[${performance.now().toFixed(0)}ms]`, ...a) : () => {};

  audio.src = "./hacker-fables.mp3";
  ui.style.display = "flex";

  const ids = Object.keys(map);
  let activeId = null;
  log("init", ids.length, "blocks", "map ids:", ids.join(","));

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
      const old = document.querySelector(`[data-audio-id="${activeId}"]`);
      if (old) old.classList.remove("active");
    }
    const el = document.querySelector(`[data-audio-id="${id}"]`);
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
    log("seekRelative ->", targetId, `text="${document.querySelector(`[data-audio-id="${targetId}"]`)?.textContent.slice(0, 60) || "?"}"`);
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
  document.querySelectorAll("[data-audio-id]").forEach(el => {
    el.addEventListener("click", e => {
      if (e.target.tagName === "A") return;
      const id = el.getAttribute("data-audio-id");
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
});
