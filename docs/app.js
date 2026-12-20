(function () {
  var BEST_KEY = "paper-airplane-m1-best-score";
  var STALL = PaperSim.ALPHA_STALL_RAD;
  var GUST_START = 0.40;
  var GUST_END = 1.10;

  var design = Object.assign({}, PaperSim.PRESETS.balanced);
  var activePreset = "balanced";
  var preview = null;
  var played = null;
  var playedDesign = null;
  var playing = false;
  var playStart = 0;
  var sling = null;
  var PULL_MS = 280;
  var SNAP_MS = 150;
  var cam = { ppm: 40, originR: -0.4, ready: false };
  var lastFrame = 0;

  var canvas = document.getElementById("view");
  var ctx = canvas.getContext("2d");
  var app = document.getElementById("app");
  var launchedPreset = activePreset;

  function trackEvent(name, data) {
    try {
      if (window.umami && typeof window.umami.track === "function") {
        window.umami.track(name, data);
      }
    } catch (_) {}
  }

  var els = {
    best: document.getElementById("best"),
    score: document.getElementById("score"),
    total: document.getElementById("total"),
    newbest: document.getElementById("newbest"),
    range: document.getElementById("range-line"),
    time: document.getElementById("time-line"),
    stab: document.getElementById("stab-line"),
    land: document.getElementById("land-line"),
    tip: document.getElementById("tip"),
    trim: document.getElementById("trimline"),
    launch: document.getElementById("launch"),
    replay: document.getElementById("replay"),
    reset: document.getElementById("reset"),
    stall: document.getElementById("stall-badge"),
    gust: document.getElementById("gust-badge"),
    telR: document.getElementById("tel-r"),
    telH: document.getElementById("tel-h"),
    telV: document.getElementById("tel-v"),
    telA: document.getElementById("tel-a"),
    telPitch: document.getElementById("tel-pitch"),
    cg: document.getElementById("cg"),
    elevator: document.getElementById("elevator"),
    area: document.getElementById("area"),
    aspect: document.getElementById("aspect"),
    oswald: document.getElementById("oswald"),
    speed: document.getElementById("speed"),
    angle: document.getElementById("angle"),
    wind: document.getElementById("wind"),
    flash: document.getElementById("flash")
  };

  function readBest() {
    try {
      var stored = localStorage.getItem(BEST_KEY);
      if (stored === null || stored === "") {
        return null;
      }
      var value = Number(stored);
      return Number.isFinite(value) ? value : null;
    } catch (error) {
      return null;
    }
  }

  function showBest() {
    var best = readBest();
    els.best.textContent = best === null ? "Best —" : "Best " + best;
  }

  function fmt(value, digits) {
    var text = Number(value).toFixed(digits);
    return text.replace("-", "−");
  }

  function syncSliders() {
    var info = PaperSim.describe(design);
    els.cg.value = String(Math.round(info.cg_frac * 100));
    els.elevator.value = String(info.elevator_up_deg);
    els.area.value = String(info.wing_area_m2);
    els.aspect.value = String(info.aspect_ratio);
    els.oswald.value = String(info.oswald_efficiency);
    els.speed.value = String(info.v0_m_s);
    els.angle.value = String(info.gamma0_deg);
    els.wind.checked = !!info.wind_gust;
    document.getElementById("cg-out").textContent = Math.round(info.cg_frac * 100) + "% chord";
    document.getElementById("elev-out").textContent = fmt(info.elevator_up_deg, 1) + "°";
    document.getElementById("area-out").textContent = Number(info.wing_area_m2).toFixed(3) + " m²";
    document.getElementById("aspect-out").textContent = Number(info.aspect_ratio).toFixed(2);
    document.getElementById("oswald-out").textContent = Number(info.oswald_efficiency).toFixed(2);
    document.getElementById("speed-out").textContent = fmt(info.v0_m_s, 2) + " m/s";
    document.getElementById("angle-out").textContent = fmt(info.gamma0_deg, 1) + "°";
    paintTrim(info);
    paintPresets();
  }

  function paintTrim(info) {
    var mode = info.use_pitch ? "Pitch and stall" : "Point mass";
    var margin = Math.round(info.static_margin * 100);
    if (!info.attached) {
      els.trim.textContent = mode + " · static margin " + margin + "% · no stable attached trim";
      return;
    }
    els.trim.textContent =
      mode +
      " · α trim " + fmt(info.trim_alpha_deg, 1) + "° · L/D " + info.trim_ld.toFixed(2) +
      " · margin " + margin + "% · glide " + fmt(info.glide_v_m_s, 2) + " m/s at " +
      fmt(info.glide_gamma_deg, 1) + "°";
  }

  function paintPresets() {
    var buttons = document.querySelectorAll(".presets button");
    for (var i = 0; i < buttons.length; i++) {
      var on = buttons[i].getAttribute("data-preset") === activePreset;
      buttons[i].classList.toggle("active", on);
      buttons[i].setAttribute("aria-pressed", on ? "true" : "false");
    }
  }

  function recomputePreview() {
    preview = PaperSim.simulate(design);
    if (!playing) {
      draw(performance.now());
    }
  }

  function shownFlight() {
    return playing || played ? (playing ? preview : played) : preview;
  }

  function stateAt(flight, time) {
    var t = flight.t;
    var last = t.length - 1;
    if (time <= t[0]) {
      return pack(flight, 0, 0);
    }
    if (time >= t[last]) {
      return pack(flight, last, 0);
    }
    var lo = 0;
    var hi = last;
    while (hi - lo > 1) {
      var mid = (lo + hi) >> 1;
      if (t[mid] <= time) {
        lo = mid;
      } else {
        hi = mid;
      }
    }
    var span = t[hi] - t[lo];
    var u = span === 0 ? 0 : (time - t[lo]) / span;
    return {
      t: time,
      v: lerp(flight.v[lo], flight.v[hi], u),
      gamma: lerp(flight.gamma[lo], flight.gamma[hi], u),
      h: lerp(flight.h[lo], flight.h[hi], u),
      r: lerp(flight.r[lo], flight.r[hi], u),
      alpha: lerp(flight.alpha[lo], flight.alpha[hi], u),
      stalled: flight.stalled[lo] || flight.stalled[hi] ? 1 : 0,
      index: lo
    };
  }

  function pack(flight, index) {
    return {
      t: flight.t[index],
      v: flight.v[index],
      gamma: flight.gamma[index],
      h: flight.h[index],
      r: flight.r[index],
      alpha: flight.alpha[index],
      stalled: flight.stalled[index],
      index: index
    };
  }

  function lerp(a, b, u) {
    return a + (b - a) * u;
  }

  function playTime(now) {
    if (!playing || !preview) {
      return null;
    }
    return Math.max(0, (now - playStart) / 1000);
  }

  function currentSample(now) {
    var flight = playing ? preview : played || preview;
    if (!flight) {
      return null;
    }
    if (playing) {
      var time = playTime(now);
      if (time >= flight.t[flight.t.length - 1]) {
        finishPlayback();
        return stateAt(played, played.t[played.t.length - 1]);
      }
      return stateAt(flight, time);
    }
    if (played) {
      return stateAt(played, played.t[played.t.length - 1]);
    }
    return stateAt(flight, 0);
  }

  function finishPlayback() {
    playing = false;
    played = preview;
    playedDesign = Object.assign({}, design);
    els.replay.disabled = false;
    showScore(PaperSim.scoreFlight(played, playedDesign));
  }

  function showScore(score) {
    var previous = readBest();
    var isNew = previous === null || score.total > previous;
    if (isNew) {
      try {
        localStorage.setItem(BEST_KEY, String(score.total));
      } catch (error) {
        /* The best-score badge is optional if storage is blocked. */
      }
      showBest();
    }
    els.total.textContent = String(score.total);
    els.range.textContent = score.range_m.toFixed(2) + " m · " + score.range_points + "/35";
    els.time.textContent = score.duration_s.toFixed(2) + " s · " + score.duration_points + "/20";
    els.stab.textContent = score.stability_points + "/25";
    els.land.textContent = score.landing_points + "/20";
    els.tip.textContent = score.feedback;
    els.newbest.hidden = !isNew;
    els.score.hidden = false;
    app.classList.add("scored");
    cam.ready = false;
    requestAnimationFrame(draw);
    var totalScore = score.total;
    var rangeMeters = score.range_m;
    trackEvent("flight_complete", {
      score: Math.round(totalScore),
      range_m: Number(rangeMeters.toFixed(1))
    });
  }

  function hideScore() {
    els.score.hidden = true;
    app.classList.remove("scored");
  }

  function paintTelemetry(sample) {
    if (!sample) {
      return;
    }
    var pitch = sample.alpha + sample.gamma;
    els.telR.innerHTML = sample.r.toFixed(2) + "<small> m</small>";
    els.telH.innerHTML = Math.max(0, sample.h).toFixed(2) + "<small> m</small>";
    els.telV.innerHTML = sample.v.toFixed(2) + "<small> m/s</small>";
    els.telA.textContent = fmt(sample.alpha * 180 / Math.PI, 1) + "°";
    els.telPitch.textContent = "θ " + fmt(pitch * 180 / Math.PI, 1) + "°";
    var gustOn = !!(playing ? design.wind_gust : playedDesign && played ? playedDesign.wind_gust : design.wind_gust);
    var inGust = sample.t >= GUST_START && sample.t <= GUST_END;
    els.stall.hidden = !(sample.stalled || sample.alpha >= STALL);
    els.gust.hidden = !(gustOn && inGust && (playing || !played));
  }

  function resize() {
    var rect = canvas.getBoundingClientRect();
    var dpr = Math.min(window.devicePixelRatio || 1, 2.5);
    var width = Math.max(1, Math.round(rect.width * dpr));
    var height = Math.max(1, Math.round(rect.height * dpr));
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
  }

  function boundsFor(flight, timeLimit) {
    var rMin = 0;
    var rMax = 1;
    var hMax = 2;
    var until = timeLimit === null ? Infinity : timeLimit;
    for (var i = 0; i < flight.t.length; i++) {
      if (flight.t[i] > until) {
        break;
      }
      rMin = Math.min(rMin, flight.r[i]);
      rMax = Math.max(rMax, flight.r[i]);
      hMax = Math.max(hMax, flight.h[i]);
    }
    return { rMin: rMin, rMax: rMax, hMax: hMax };
  }

  function targetCamera(width, height, flight, timeLimit) {
    var box = boundsFor(flight, timeLimit);
    var leftPad = 48;
    var rightPad = 18;
    var topPad = 16;
    var bottomPad = 26;
    var spanR = Math.max(2.6, (box.rMax - box.rMin) * 1.18 + 1.15);
    var spanH = Math.max(2.5, box.hMax + 0.55);
    var ppm = Math.min((width - leftPad - rightPad) / spanR, (height - topPad - bottomPad) / spanH);
    ppm = Math.max(12, Math.min(ppm, 160));
    return {
      ppm: ppm,
      originR: box.rMin - 0.45,
      groundY: height - bottomPad
    };
  }

  function ease(current, target, dt, tau) {
    var k = 1 - Math.exp(-Math.max(0, dt) / tau);
    return current + (target - current) * k;
  }

  function draw(now) {
    resize();
    var dpr = Math.min(window.devicePixelRatio || 1, 2.5);
    var width = canvas.width / dpr;
    var height = canvas.height / dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    var flight = playing ? preview : played || preview;
    var sample = currentSample(now);
    var dt = lastFrame ? Math.min(0.05, (now - lastFrame) / 1000) : 0.016;
    lastFrame = now;
    if (flight && sample) {
      var limit = playing ? sample.t + 0.85 : null;
      var target = targetCamera(width, height, flight, limit);
      if (!cam.ready) {
        cam.ppm = target.ppm;
        cam.originR = target.originR;
        cam.ready = true;
      } else {
        cam.ppm = ease(cam.ppm, target.ppm, dt, 0.32);
        cam.originR = ease(cam.originR, target.originR, dt, 0.28);
      }
      cam.groundY = target.groundY;
      paintScene(width, height, flight, sample, !playing && !played, now);
      paintTelemetry(sample);
    }
    if (playing) {
      requestAnimationFrame(draw);
    }
  }

  function paintScene(width, height, flight, sample, ghost, now) {
    var groundY = cam.groundY;
    var sky = ctx.createLinearGradient(0, 0, 0, Math.max(groundY, 1));
    sky.addColorStop(0, "#0b2a6b");
    sky.addColorStop(0.55, "#1a4c86");
    sky.addColorStop(1, "#e07a3a");
    ctx.fillStyle = sky;
    ctx.fillRect(0, 0, width, height);
    ctx.fillStyle = "#1a2a24";
    ctx.fillRect(0, groundY, width, height - groundY);
    ctx.strokeStyle = "rgba(201, 210, 200, 0.85)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(0, groundY);
    ctx.lineTo(width, groundY);
    ctx.stroke();

    drawAltitudeScale(width, height, groundY);
    drawGroundMarks(width, groundY);
    drawTrail(flight, sample, ghost);
    var pouch = drawSlingshot(flight, sample, ghost, now);
    drawAirplane(sample, pouch);
    drawReleaseFlash(sample, now);
  }

  function slingAmount(now, ghost) {
    if (playing && sling) {
      var elapsed = now - sling.start;
      if (elapsed < PULL_MS) {
        var u = elapsed / PULL_MS;
        var eased = 1 - Math.pow(1 - u, 3);
        return 0.38 + 0.62 * eased;
      }
      if (elapsed < PULL_MS + SNAP_MS) {
        var s = (elapsed - PULL_MS) / SNAP_MS;
        return Math.max(0, 1 - Math.pow(s, 0.35));
      }
      return 0;
    }
    return ghost ? 0.38 : 0;
  }

  function flightAxes(gamma) {
    return {
      x: Math.cos(gamma),
      y: -Math.sin(gamma)
    };
  }

  function drawSlingshot(flight, sample, ghost, now) {
    var pull = slingAmount(now, ghost);
    var hold = ghost || (playing && sling && now - sling.start < PULL_MS + SNAP_MS + 420);
    if (!hold && sample.t > 0.35) {
      return null;
    }
    var origin = stateAt(flight, 0);
    var at = toScreen(origin.r, Math.max(0, origin.h));
    var dir = flightAxes(origin.gamma);
    var backX = -dir.x;
    var backY = -dir.y;
    var perpX = -dir.y;
    var perpY = dir.x;
    var forkX = at[0] + backX * 10;
    var forkY = at[1] + 34;
    var span = 18;
    var prong = 26;
    var leftX = forkX + perpX * span - backX * prong;
    var leftY = forkY + perpY * span - backY * prong;
    var rightX = forkX - perpX * span - backX * prong;
    var rightY = forkY - perpY * span - backY * prong;
    var stretch = 8 + pull * 36;
    var pouch = null;
    if (pull > 0.04 && (ghost || (sling && now - sling.start < PULL_MS + SNAP_MS))) {
      pouch = [at[0] + backX * stretch, at[1] + backY * stretch];
    } else {
      pouch = [at[0], at[1]];
    }
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.strokeStyle = "#8a3d2b";
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(forkX, forkY + 18);
    ctx.lineTo(forkX, forkY);
    ctx.stroke();
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(leftX, leftY);
    ctx.lineTo(forkX, forkY);
    ctx.lineTo(rightX, rightY);
    ctx.stroke();
    ctx.strokeStyle = pull > 0.7 ? "#e07a3a" : "#c4553a";
    ctx.lineWidth = 2.4;
    ctx.beginPath();
    ctx.moveTo(leftX, leftY);
    ctx.quadraticCurveTo(pouch[0] - perpX * 3, pouch[1] - perpY * 3, pouch[0], pouch[1]);
    ctx.quadraticCurveTo(pouch[0] + perpX * 3, pouch[1] + perpY * 3, rightX, rightY);
    ctx.stroke();
    if (pull > 0.2) {
      return pouch;
    }
    return null;
  }

  function drawReleaseFlash(sample, now) {
    if (!playing || !sling) {
      return;
    }
    var elapsed = now - sling.start;
    var snap = PULL_MS;
    if (elapsed < snap || elapsed > snap + 220) {
      return;
    }
    var u = (elapsed - snap) / 220;
    var at = toScreen(sample.r, Math.max(0, sample.h));
    ctx.beginPath();
    ctx.arc(at[0], at[1], 18 + u * 46, 0, Math.PI * 2);
    ctx.strokeStyle = "rgba(255, 244, 214, " + (1 - u).toFixed(3) + ")";
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  function toScreen(r, h) {
    return [48 + (r - cam.originR) * cam.ppm, cam.groundY - h * cam.ppm];
  }

  function niceStep(ppm) {
    var steps = [1, 2, 5, 10, 20];
    for (var i = 0; i < steps.length; i++) {
      if (steps[i] * ppm >= 56) {
        return steps[i];
      }
    }
    return 20;
  }

  function drawGroundMarks(width, groundY) {
    var step = niceStep(cam.ppm);
    var r0 = cam.originR - 1;
    var r1 = cam.originR + width / cam.ppm + 1;
    var start = Math.floor(r0 / step) * step;
    ctx.font = "12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    ctx.textAlign = "center";
    ctx.textBaseline = "top";
    for (var r = start; r <= r1; r += step) {
      var x = toScreen(r, 0)[0];
      if (x < 36 || x > width - 8) {
        continue;
      }
      ctx.strokeStyle = "rgba(201, 210, 200, 0.55)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(x, groundY);
      ctx.lineTo(x, groundY + 8);
      ctx.stroke();
      ctx.fillStyle = "rgba(232, 237, 245, 0.82)";
      ctx.fillText(String(Math.round(r)) + " m", x, groundY + 10);
    }
  }

  function drawAltitudeScale(width, height, groundY) {
    var step = cam.ppm >= 36 ? 1 : 2;
    ctx.font = "12px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace";
    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    var hMax = (groundY - 8) / cam.ppm;
    for (var h = step; h <= hMax + 0.01; h += step) {
      var y = groundY - h * cam.ppm;
      if (y < 12) {
        continue;
      }
      ctx.strokeStyle = "rgba(232, 237, 245, 0.16)";
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(44, y);
      ctx.lineTo(width, y);
      ctx.stroke();
      ctx.fillStyle = "rgba(232, 237, 245, 0.88)";
      ctx.fillText(String(h) + " m", 8, y);
    }
  }

  function drawTrail(flight, sample, ghost) {
    ctx.beginPath();
    var started = false;
    var last = ghost ? flight.t.length : sample.index + 1;
    for (var i = 0; i < last && i < flight.t.length; i++) {
      var point = toScreen(flight.r[i], Math.max(0, flight.h[i]));
      if (!started) {
        ctx.moveTo(point[0], point[1]);
        started = true;
      } else {
        ctx.lineTo(point[0], point[1]);
      }
    }
    if (!ghost) {
      var tip = toScreen(sample.r, Math.max(0, sample.h));
      ctx.lineTo(tip[0], tip[1]);
    }
    ctx.strokeStyle = ghost ? "rgba(244, 214, 140, 0.75)" : "#f0c14a";
    ctx.lineWidth = ghost ? 2 : 2.5;
    ctx.setLineDash(ghost ? [5, 6] : []);
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.stroke();
    ctx.setLineDash([]);
  }

  function drawAirplane(sample, pouch) {
    var at = pouch || toScreen(sample.r, Math.max(0, sample.h));
    var stalled = sample.stalled || sample.alpha >= STALL;
    ctx.save();
    ctx.translate(at[0], at[1]);
    ctx.rotate(-(sample.alpha + sample.gamma));
    var length = 62;
    ctx.beginPath();
    ctx.moveTo(length * 0.58, 0);
    ctx.lineTo(-length * 0.42, length * 0.20);
    ctx.lineTo(-length * 0.18, 0);
    ctx.lineTo(-length * 0.42, -length * 0.20);
    ctx.closePath();
    ctx.fillStyle = stalled ? "#f6d0c6" : "#f6f1e7";
    ctx.strokeStyle = stalled ? "#e85d4c" : "#241c16";
    ctx.lineWidth = 1.6;
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(length * 0.05, 0);
    ctx.lineTo(-length * 0.18, 0);
    ctx.strokeStyle = stalled ? "#e85d4c" : "#b7ab9b";
    ctx.stroke();
    ctx.restore();

    ctx.save();
    ctx.translate(at[0], at[1]);
    ctx.rotate(-sample.gamma);
    ctx.strokeStyle = "rgba(232, 237, 245, 0.85)";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(8, 0);
    ctx.lineTo(8 + Math.max(16, Math.min(40, sample.v * 6)), 0);
    ctx.stroke();
    ctx.restore();

    ctx.fillStyle = stalled ? "#e85d4c" : "#1c1915";
    ctx.beginPath();
    ctx.arc(at[0], at[1], 2.4, 0, Math.PI * 2);
    ctx.fill();
  }

  function armFlight(flight) {
    preview = flight;
    played = null;
    hideScore();
    playing = true;
    var now = performance.now();
    sling = { start: now, release: PULL_MS + SNAP_MS };
    playStart = now + sling.release;
    cam.ready = false;
    els.replay.disabled = true;
    els.launch.classList.add("firing");
    window.setTimeout(function () {
      els.launch.classList.remove("firing");
    }, sling.release);
    window.setTimeout(function () {
      els.flash.classList.remove("pop");
      void els.flash.offsetWidth;
      els.flash.classList.add("pop");
    }, PULL_MS);
    lastFrame = 0;
    requestAnimationFrame(draw);
  }

  function launch() {
    var currentPresetOrCustom = activePreset || "custom";
    var windEnabled = !!design.wind_gust;
    var isReplay = false;
    launchedPreset = currentPresetOrCustom;
    trackEvent("launch", {
      preset: currentPresetOrCustom,
      wind: Boolean(windEnabled),
      replay: Boolean(isReplay)
    });
    armFlight(PaperSim.simulate(design));
  }

  function replay() {
    if (!played) {
      return;
    }
    var flight = played;
    var currentPresetOrCustom = launchedPreset || "custom";
    design = Object.assign({}, playedDesign);
    var windEnabled = !!design.wind_gust;
    var isReplay = true;
    activePreset = null;
    syncSliders();
    trackEvent("launch", {
      preset: currentPresetOrCustom,
      wind: Boolean(windEnabled),
      replay: Boolean(isReplay)
    });
    armFlight(flight);
  }

  function reset() {
    playing = false;
    sling = null;
    played = null;
    playedDesign = null;
    design = Object.assign({}, PaperSim.PRESETS.balanced);
    activePreset = "balanced";
    els.replay.disabled = true;
    hideScore();
    syncSliders();
    cam.ready = false;
    recomputePreview();
  }

  function onSlider(partial) {
    activePreset = null;
    design = Object.assign({}, design, partial, { name: "Custom" });
    if (!playing) {
      syncSliders();
      recomputePreview();
    } else {
      syncSliders();
    }
  }

  els.cg.addEventListener("input", function () {
    onSlider({ cg_frac: Number(els.cg.value) / 100 });
  });
  els.elevator.addEventListener("input", function () {
    onSlider({ elevator_up_deg: Number(els.elevator.value) });
  });
  els.area.addEventListener("input", function () {
    onSlider({ wing_area_m2: Number(els.area.value) });
  });
  els.aspect.addEventListener("input", function () {
    onSlider({ aspect_ratio: Number(els.aspect.value) });
  });
  els.oswald.addEventListener("input", function () {
    onSlider({ oswald_efficiency: Number(els.oswald.value) });
  });
  els.speed.addEventListener("input", function () {
    var gamma = design.gamma0_deg;
    if (gamma === null || gamma === undefined) {
      gamma = PaperSim.describe(design).gamma0_deg;
    }
    onSlider({ v0_m_s: Number(els.speed.value), gamma0_deg: gamma });
  });
  els.angle.addEventListener("input", function () {
    var speed = design.v0_m_s;
    if (speed === null || speed === undefined) {
      speed = PaperSim.describe(design).v0_m_s;
    }
    onSlider({ gamma0_deg: Number(els.angle.value), v0_m_s: speed });
  });
  els.wind.addEventListener("change", function () {
    onSlider({ wind_gust: els.wind.checked });
  });

  var presetButtons = document.querySelectorAll(".presets button");
  for (var i = 0; i < presetButtons.length; i++) {
    presetButtons[i].addEventListener("click", function (event) {
      var key = event.currentTarget.getAttribute("data-preset");
      trackEvent("preset", { preset: key });
      if (playing) {
        playing = false;
        sling = null;
      }
      design = Object.assign({}, PaperSim.PRESETS[key]);
      activePreset = key;
      played = null;
      els.replay.disabled = true;
      hideScore();
      syncSliders();
      cam.ready = false;
      recomputePreview();
    });
  }

  els.launch.addEventListener("click", launch);
  els.replay.addEventListener("click", replay);
  els.reset.addEventListener("click", reset);

  document.addEventListener("keydown", function (event) {
    if (event.code === "Space" && event.target.tagName !== "INPUT") {
      event.preventDefault();
      launch();
    }
  });

  window.addEventListener("resize", function () {
    cam.ready = false;
    if (!playing) {
      draw(performance.now());
    }
  });

  showBest();
  syncSliders();
  recomputePreview();
})();
