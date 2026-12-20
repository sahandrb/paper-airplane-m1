/* Point-mass paper airplane for the web lab.
   Same equations as paper_airplane.flightlab. The homework glide is
   Stengel's Example 1.3-1; CG, elevator, stall, and wind are the extensions
   documented there. */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  root.PaperSim = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  var H_AC = 0.25;
  var KN_DESIGN = 0.10;
  var H_CG_DESIGN = H_AC - KN_DESIGN;
  var FLAP_CHORD_FRACTION = 0.25;
  var ALPHA_STALL_RAD = 16.0 * Math.PI / 180.0;
  var STALL_BLEND_RAD = 4.0 * Math.PI / 180.0;
  var CD_DELTA2 = 0.15;
  var FLAT_PLATE_CD = 1.28;
  var CP_AFT_SHIFT = 0.22;
  var KN_PITCH = 0.04;
  var RADIUS_GYRATION_CHORD = 0.28;
  var CM_Q = -0.35;
  var HEADWIND_M_S = 0.45;
  var GUST_START_S = 0.40;
  var GUST_DURATION_S = 0.70;
  var GUST_PEAK_M_S = 0.32;
  var DT_S = 0.001;
  var OUTPUT_DT_S = 0.02;
  var HORIZON_S = 20.0;
  var V_MIN_M_S = 0.05;
  var S_MIN = 0.010;
  var S_MAX = 0.030;
  var AR_MIN = 0.50;
  var AR_MAX = 2.40;
  var E_MIN = 0.60;
  var E_MAX = 1.00;
  var CG_MIN = 0.02;
  var CG_MAX = 0.55;
  var ELEV_MIN_DEG = -12.0;
  var ELEV_MAX_DEG = 12.0;
  var V_MIN_LAUNCH = 1.0;
  var V_MAX_LAUNCH = 12.0;
  var GAMMA_MIN_DEG = -40.0;
  var GAMMA_MAX_DEG = 50.0;
  var RANGE_POINTS = 35.0;
  var DURATION_POINTS = 20.0;
  var STABILITY_POINTS = 25.0;
  var LANDING_POINTS = 20.0;
  var RANGE_SCALE_M = 6.5;
  var TIME_SCALE_S = 3.2;
  var PHUGOID_SCALE_M = 0.16;
  var STALL_SCORE_WEIGHT = 0.88;
  var SINK_REF_M_S = 0.72;
  var SINK_SCALE_M_S = 1.05;
  var HOMEWORK_AR = 0.86;

  var HOME = {
    wing_area_m2: 0.017,
    aspect_ratio: 0.86,
    oswald_efficiency: 0.9,
    mass_kg: 0.003,
    gravity_m_s2: 9.8,
    density_kg_m3: 1.225,
    cd0: 0.02,
    h0_m: 2.0,
    r0_m: 0.0,
    pi_homework: 3.141592
  };

  function clamp(value, low, high) {
    return value < low ? low : value > high ? high : value;
  }

  function deg(rad) {
    return rad * 180.0 / Math.PI;
  }

  function rad(value) {
    return value * Math.PI / 180.0;
  }

  function sanitize(design) {
    design = design || {};
    return {
      wing_area_m2: clamp(num(design.wing_area_m2, HOME.wing_area_m2), S_MIN, S_MAX),
      aspect_ratio: clamp(num(design.aspect_ratio, HOME.aspect_ratio), AR_MIN, AR_MAX),
      oswald_efficiency: clamp(num(design.oswald_efficiency, HOME.oswald_efficiency), E_MIN, E_MAX),
      cg_frac: clamp(num(design.cg_frac, H_CG_DESIGN), CG_MIN, CG_MAX),
      elevator_up_deg: clamp(num(design.elevator_up_deg, 0.0), ELEV_MIN_DEG, ELEV_MAX_DEG),
      v0_m_s: design.v0_m_s === undefined || design.v0_m_s === null ? null : design.v0_m_s,
      gamma0_deg: design.gamma0_deg === undefined || design.gamma0_deg === null ? null : design.gamma0_deg,
      wind_gust: !!design.wind_gust,
      name: design.name || "Custom"
    };
  }

  function num(value, fallback) {
    return value === undefined || value === null || value === "" ? fallback : +value;
  }

  function configFor(design) {
    design = sanitize(design);
    return {
      wing_area_m2: design.wing_area_m2,
      aspect_ratio: design.aspect_ratio,
      oswald_efficiency: design.oswald_efficiency,
      mass_kg: HOME.mass_kg,
      gravity_m_s2: HOME.gravity_m_s2,
      density_kg_m3: HOME.density_kg_m3,
      cd0: HOME.cd0,
      h0_m: HOME.h0_m,
      r0_m: HOME.r0_m,
      pi_homework: HOME.pi_homework
    };
  }

  function flapDerivatives(cla) {
    var thetaH = Math.acos(2.0 * FLAP_CHORD_FRACTION - 1.0);
    var tau = 1.0 - (thetaH - Math.sin(thetaH)) / Math.PI;
    var cmDelta2d = -0.5 * Math.sin(thetaH) * (1.0 - Math.cos(thetaH));
    var scale = cla / (2.0 * Math.PI);
    return { clDelta: tau * cla, cmDelta: cmDelta2d * scale };
  }

  function buildAero(config) {
    var piHw = config.pi_homework;
    var aspect = config.aspect_ratio;
    var cla = piHw * aspect / (1.0 + Math.sqrt(1.0 + (aspect / 2.0) * (aspect / 2.0)));
    var eps = 1.0 / (piHw * config.oswald_efficiency * aspect);
    var cl = Math.sqrt(config.cd0 / eps);
    var cd = config.cd0 + eps * cl * cl;
    var alpha = cl / cla;
    var flap = flapDerivatives(cla);
    var chord = Math.sqrt(config.wing_area_m2 / aspect);
    var iy = config.mass_kg * (RADIUS_GYRATION_CHORD * chord) * (RADIUS_GYRATION_CHORD * chord);
    return {
      cla: cla,
      epsilon: eps,
      clStar: cl,
      cdStar: cd,
      alphaStar: alpha,
      clDelta: flap.clDelta,
      cmDelta: flap.cmDelta,
      cd0: config.cd0,
      chord: chord,
      iy: iy
    };
  }

  function solveTrim(design, aero) {
    design = sanitize(design);
    if (!aero) {
      aero = buildAero(configFor(design));
    }
    var ddelta = -rad(design.elevator_up_deg);
    var margin = H_AC - design.cg_frac;
    if (margin < 1.0e-4) {
      return {
        cl: aero.clStar,
        cd: aero.cdStar,
        alpha: aero.alphaStar,
        staticMargin: margin,
        ddelta: ddelta,
        attached: false,
        usePitch: true,
        ld: aero.clStar / aero.cdStar
      };
    }
    var cl = (aero.clStar * KN_DESIGN + aero.cmDelta * ddelta) / margin;
    var alpha = aero.alphaStar + (cl - aero.clStar - aero.clDelta * ddelta) / aero.cla;
    var cd = aero.cd0 + aero.epsilon * cl * cl + CD_DELTA2 * ddelta * ddelta;
    var attached = margin >= KN_PITCH && alpha <= ALPHA_STALL_RAD && cl > 0.0;
    var ld = cd > 0.0 ? cl / cd : 0.0;
    return {
      cl: cl,
      cd: cd,
      alpha: alpha,
      staticMargin: margin,
      ddelta: ddelta,
      attached: attached,
      usePitch: !attached,
      ld: ld
    };
  }

  function verticalBalanceSpeed(cl, cd, config) {
    var gamma = -Math.atan(cd / cl);
    var denom = config.density_kg_m3 * config.wing_area_m2 * (
      cl * Math.cos(gamma) - cd * Math.sin(gamma)
    );
    return Math.sqrt(2.0 * config.mass_kg * config.gravity_m_s2 / denom);
  }

  function geometryEquilibrium(design) {
    var config = configFor(design);
    var aero = buildAero(config);
    var gamma = -Math.atan(aero.cdStar / aero.clStar);
    return { speed: verticalBalanceSpeed(aero.clStar, aero.cdStar, config), gamma: gamma };
  }

  function equilibriumLaunch(design) {
    design = sanitize(design);
    var config = configFor(design);
    var aero = buildAero(config);
    var trim = solveTrim(design, aero);
    if (trim.attached && trim.cl > 0.02 && trim.cd > 0.0) {
      var gamma = -Math.atan(trim.cd / trim.cl);
      return { speed: verticalBalanceSpeed(trim.cl, trim.cd, config), gamma: gamma };
    }
    var star = -Math.atan(aero.cdStar / aero.clStar);
    return { speed: verticalBalanceSpeed(aero.clStar, aero.cdStar, config), gamma: star };
  }

  function launchState(design) {
    design = sanitize(design);
    var config = configFor(design);
    var aero = buildAero(config);
    var trim = solveTrim(design, aero);
    var speedStar;
    var gammaStar;
    if (design.v0_m_s === null || design.gamma0_deg === null) {
      var eq = geometryEquilibrium(design);
      speedStar = eq.speed;
      gammaStar = eq.gamma;
    } else {
      speedStar = design.v0_m_s;
      gammaStar = rad(design.gamma0_deg);
    }
    var speed0 = design.v0_m_s === null ? speedStar : design.v0_m_s;
    var gamma0 = design.gamma0_deg === null ? gammaStar : rad(design.gamma0_deg);
    speed0 = clamp(speed0, V_MIN_LAUNCH, V_MAX_LAUNCH);
    gamma0 = clamp(gamma0, rad(GAMMA_MIN_DEG), rad(GAMMA_MAX_DEG));
    return { design: design, config: config, aero: aero, trim: trim, speed0: speed0, gamma0: gamma0 };
  }

  function upwash(timeS, enabled) {
    if (!enabled) {
      return 0.0;
    }
    if (timeS < GUST_START_S || timeS > GUST_START_S + GUST_DURATION_S) {
      return 0.0;
    }
    var phase = (timeS - GUST_START_S) / GUST_DURATION_S;
    return 0.5 * GUST_PEAK_M_S * (1.0 - Math.cos(2.0 * Math.PI * phase));
  }

  function smoothstep(x) {
    if (x <= 0.0) {
      return 0.0;
    }
    if (x >= 1.0) {
      return 1.0;
    }
    return x * x * (3.0 - 2.0 * x);
  }

  function aeroAt(alpha, ddelta, hCg, aero) {
    var clLin = aero.clStar + aero.cla * (alpha - aero.alphaStar) + aero.clDelta * ddelta;
    var cdLin = aero.cd0 + aero.epsilon * clLin * clLin + CD_DELTA2 * ddelta * ddelta;
    var weight = smoothstep((Math.abs(alpha) - ALPHA_STALL_RAD) / STALL_BLEND_RAD);
    var clPlate = Math.sin(2.0 * alpha);
    var cdPlate = FLAT_PLATE_CD * Math.sin(alpha) * Math.sin(alpha) + aero.cd0;
    var cl = (1.0 - weight) * clLin + weight * clPlate;
    var cd = (1.0 - weight) * cdLin + weight * cdPlate;
    var hCp = H_AC + CP_AFT_SHIFT * weight;
    var normal = cl * Math.cos(alpha) + cd * Math.sin(alpha);
    var cm = aero.clStar * KN_DESIGN + aero.cmDelta * ddelta + normal * (hCg - hCp);
    return { cl: cl, cd: cd, cm: cm, weight: weight };
  }

  function pointMassDeriv(state, timeS, pack) {
    var airspeed = state[0];
    var gamma = state[1];
    if (airspeed < V_MIN_M_S) {
      return [0.0, 0.0, 0.0, 0.0];
    }
    var alpha = pack.trim.alpha + Math.atan2(upwash(timeS, pack.design.wind_gust), airspeed);
    var aero = aeroAt(alpha, pack.trim.ddelta, pack.design.cg_frac, pack.aero);
    var dynamic = 0.5 * pack.config.density_kg_m3 * airspeed * airspeed;
    var mass = pack.config.mass_kg;
    var gravity = pack.config.gravity_m_s2;
    var area = pack.config.wing_area_m2;
    var dAirspeed = (-aero.cd * dynamic * area - mass * gravity * Math.sin(gamma)) / mass;
    var dGamma = (aero.cl * dynamic * area - mass * gravity * Math.cos(gamma)) / (mass * airspeed);
    var dAltitude = airspeed * Math.sin(gamma);
    var wind = pack.design.wind_gust ? -HEADWIND_M_S : 0.0;
    var dRange = airspeed * Math.cos(gamma) + wind;
    return [dAirspeed, dGamma, dAltitude, dRange];
  }

  function pitchDeriv(state, timeS, pack) {
    var airspeed = state[0];
    var gamma = state[1];
    var alpha = state[4];
    var pitchRate = state[5];
    if (airspeed < V_MIN_M_S) {
      return [0.0, 0.0, 0.0, 0.0, 0.0, 0.0];
    }
    var alphaEff = alpha + Math.atan2(upwash(timeS, pack.design.wind_gust), airspeed);
    var aero = aeroAt(alphaEff, pack.trim.ddelta, pack.design.cg_frac, pack.aero);
    var dynamic = 0.5 * pack.config.density_kg_m3 * airspeed * airspeed;
    var mass = pack.config.mass_kg;
    var gravity = pack.config.gravity_m_s2;
    var area = pack.config.wing_area_m2;
    var dAirspeed = (-aero.cd * dynamic * area - mass * gravity * Math.sin(gamma)) / mass;
    var dGamma = (aero.cl * dynamic * area - mass * gravity * Math.cos(gamma)) / (mass * airspeed);
    var dAltitude = airspeed * Math.sin(gamma);
    var wind = pack.design.wind_gust ? -HEADWIND_M_S : 0.0;
    var dRange = airspeed * Math.cos(gamma) + wind;
    var cmDamped = aero.cm + CM_Q * (pitchRate * pack.aero.chord) / (2.0 * airspeed);
    var dAlpha = pitchRate - dGamma;
    var dPitch = (dynamic * area * pack.aero.chord * cmDamped) / pack.aero.iy;
    return [dAirspeed, dGamma, dAltitude, dRange, dAlpha, dPitch];
  }

  function scaleAdd(state, rate, factor) {
    var out = new Array(state.length);
    for (var i = 0; i < state.length; i++) {
      out[i] = state[i] + factor * rate[i];
    }
    return out;
  }

  function rk4(state, timeS, dt, deriv, pack) {
    var k1 = deriv(state, timeS, pack);
    var k2 = deriv(scaleAdd(state, k1, 0.5 * dt), timeS + 0.5 * dt, pack);
    var k3 = deriv(scaleAdd(state, k2, 0.5 * dt), timeS + 0.5 * dt, pack);
    var k4 = deriv(scaleAdd(state, k3, dt), timeS + dt, pack);
    var step = dt / 6.0;
    var out = new Array(state.length);
    for (var i = 0; i < state.length; i++) {
      out[i] = state[i] + step * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]);
    }
    return out;
  }

  function alphaOf(state, timeS, pack, pitch) {
    var airspeed = state[0] > 0.2 ? state[0] : 0.2;
    var bump = Math.atan2(upwash(timeS, pack.design.wind_gust), airspeed);
    if (pitch) {
      return state[4] + bump;
    }
    return pack.trim.alpha + bump;
  }

  function wrapPi(angle) {
    return Math.atan2(Math.sin(angle), Math.cos(angle));
  }

  function phugoidRms(timeS, altitude) {
    var count = timeS.length;
    if (count < 4) {
      return 0.0;
    }
    var span = timeS[count - 1] - timeS[0];
    if (span < 1.0e-6) {
      return 0.0;
    }
    var start = altitude[0];
    var finish = altitude[count - 1];
    var residual = new Array(count);
    var acc = 0.0;
    for (var index = 0; index < count; index++) {
      var frac = (timeS[index] - timeS[0]) / span;
      var line = start + (finish - start) * frac;
      var delta = altitude[index] - line;
      residual[index] = delta;
      acc += delta * delta;
    }
    var turns = 0;
    var previous = residual[1] - residual[0];
    for (index = 1; index < count - 1; index++) {
      var slope = residual[index + 1] - residual[index];
      if (previous * slope < 0.0 && Math.abs(residual[index]) > 0.02) {
        turns += 1;
      }
      if (slope !== 0.0) {
        previous = slope;
      }
    }
    if (turns < 2) {
      return 0.0;
    }
    return Math.sqrt(acc / count);
  }

  function simulate(design, dt, outputDt) {
    if (dt === undefined) {
      dt = DT_S;
    }
    if (outputDt === undefined) {
      outputDt = OUTPUT_DT_S;
    }
    var pack = launchState(design);
    var pitch = pack.trim.usePitch;
    var state = pitch
      ? [pack.speed0, pack.gamma0, pack.config.h0_m, pack.config.r0_m, pack.aero.alphaStar, 0.0]
      : [pack.speed0, pack.gamma0, pack.config.h0_m, pack.config.r0_m];
    var deriv = pitch ? pitchDeriv : pointMassDeriv;
    var times = [];
    var samples = [];
    var alphas = [];
    var stalls = [];

    function push(timeS, y) {
      var alpha = alphaOf(y, timeS, pack, pitch);
      var stalled = alpha >= ALPHA_STALL_RAD ? 1 : 0;
      if (times.length && Math.abs(times[times.length - 1] - timeS) < 1.0e-8) {
        samples[samples.length - 1] = y.slice();
        alphas[alphas.length - 1] = alpha;
        stalls[stalls.length - 1] = stalled;
        times[times.length - 1] = timeS;
        return;
      }
      times.push(timeS);
      samples.push(y.slice());
      alphas.push(alpha);
      stalls.push(stalled);
    }

    push(0.0, state);
    var timeS = 0.0;
    var mark = 1;
    var terminated = "horizon";
    var steps = Math.ceil(HORIZON_S / dt);
    var finished = false;
    for (var stepIndex = 0; stepIndex < steps; stepIndex++) {
      if (state[0] < V_MIN_M_S) {
        terminated = "speed";
        finished = true;
        break;
      }
      var nxt = rk4(state, timeS, dt, deriv, pack);
      var tNext = timeS + dt;
      if (state[2] > 0.0 && nxt[2] <= 0.0) {
        var denom = state[2] - nxt[2];
        var frac = denom !== 0.0 ? state[2] / denom : 1.0;
        var hit = new Array(state.length);
        for (var i = 0; i < state.length; i++) {
          hit[i] = state[i] + frac * (nxt[i] - state[i]);
        }
        hit[2] = 0.0;
        timeS = timeS + frac * dt;
        state = hit;
        terminated = "ground";
        push(timeS, state);
        finished = true;
        break;
      }
      state = nxt;
      timeS = tNext;
      if (timeS + 1.0e-9 >= mark * outputDt) {
        push(timeS, state);
        while (mark * outputDt <= timeS + 1.0e-9) {
          mark += 1;
        }
      }
    }
    if (!finished) {
      push(timeS, state);
    }

    var v = [];
    var gamma = [];
    var altitude = [];
    var distance = [];
    for (var s = 0; s < samples.length; s++) {
      v.push(samples[s][0]);
      gamma.push(samples[s][1]);
      altitude.push(samples[s][2]);
      distance.push(samples[s][3]);
    }
    var stallSum = 0;
    for (s = 0; s < stalls.length; s++) {
      stallSum += stalls[s];
    }
    var gammaEnd = wrapPi(gamma[gamma.length - 1]);
    var sink = Math.max(0.0, -v[v.length - 1] * Math.sin(gammaEnd));
    var star = geometryEquilibrium(pack.design);
    return {
      name: pack.design.name,
      t: times,
      v: v,
      gamma: gamma,
      h: altitude,
      r: distance,
      alpha: alphas,
      stalled: stalls,
      terminated_by: terminated,
      mode: pitch ? "pitch" : "point-mass",
      stall_fraction: stallSum / stalls.length,
      phugoid_rms_m: phugoidRms(times, altitude),
      sink_m_s: sink,
      trim_alpha: pack.trim.alpha,
      trim_cl: pack.trim.cl,
      trim_cd: pack.trim.cd,
      trim_ld: pack.trim.ld,
      static_margin: pack.trim.staticMargin,
      attached: pack.trim.attached,
      v0_m_s: pack.speed0,
      gamma0_rad: pack.gamma0,
      v_star_m_s: star.speed,
      gamma_star_rad: star.gamma
    };
  }

  function roundHalfUp(value) {
    if (value >= 0.0) {
      return Math.floor(value + 0.5);
    }
    return -Math.floor(-value + 0.5);
  }

  function splitPoints(raw, caps) {
    var bounded = [];
    for (var i = 0; i < raw.length; i++) {
      bounded.push(Math.min(Math.max(0.0, raw[i]), caps[i]));
    }
    var sum = 0.0;
    for (i = 0; i < bounded.length; i++) {
      sum += bounded[i];
    }
    var total = roundHalfUp(sum);
    var floors = bounded.map(function (value) { return Math.floor(value); });
    var floorSum = 0;
    for (i = 0; i < floors.length; i++) {
      floorSum += floors[i];
    }
    var leftover = total - floorSum;
    var order = floors.map(function (_, index) { return index; });
    order.sort(function (a, b) {
      var fa = bounded[a] - floors[a];
      var fb = bounded[b] - floors[b];
      if (fa !== fb) {
        return fb - fa;
      }
      return a - b;
    });
    var parts = floors.slice();
    var cursor = 0;
    while (leftover > 0 && cursor < 16) {
      var index = order[cursor % parts.length];
      if (parts[index] < caps[index]) {
        parts[index] += 1;
        leftover -= 1;
      }
      cursor += 1;
    }
    var partSum = 0;
    for (i = 0; i < parts.length; i++) {
      partSum += parts[i];
    }
    return { parts: parts, total: partSum };
  }

  function feedbackFor(design, flight) {
    design = sanitize(design);
    var gammaEnd = wrapPi(flight.gamma[flight.gamma.length - 1]);
    var steep = gammaEnd < rad(-16.0);
    var maxGamma = flight.gamma[0];
    var maxAlpha = flight.alpha[0];
    for (var i = 1; i < flight.gamma.length; i++) {
      if (flight.gamma[i] > maxGamma) {
        maxGamma = flight.gamma[i];
      }
      if (flight.alpha[i] > maxAlpha) {
        maxAlpha = flight.alpha[i];
      }
    }
    if (flight.stall_fraction > 0.15 && design.cg_frac > H_CG_DESIGN + 0.02) {
      return "Tail-heavy CG caused stall and a wandering path — try moving the CG slightly forward.";
    }
    if (design.cg_frac < H_CG_DESIGN - 0.02 && steep) {
      return "Nose-heavy trim caused an early dive — add a little up-elevator or move the CG aft.";
    }
    if (design.elevator_up_deg < -2.0 && steep) {
      return "Down-elevator cut the trim lift and the dart dove early — add a little up-elevator trim.";
    }
    if (maxGamma > rad(180.0)) {
      return "Launch speed was far above V*, so excess lift looped the path — a slower throw stays on a glide.";
    }
    if (design.wind_gust && (flight.phugoid_rms_m > 0.03 || flight.stall_fraction > 0.02)) {
      return "The gust and headwind knocked the dart off its glide — trim back toward V* or turn the wind off to see the steady path.";
    }
    if (flight.phugoid_rms_m > 0.045 && flight.stall_fraction < 0.05) {
      return "The launch sat off the equilibrium glide, so a phugoid traded height and speed — launch closer to V* and the trim flight-path angle.";
    }
    if (
      design.aspect_ratio > HOMEWORK_AR + 0.2 &&
      flight.stall_fraction < 0.02 &&
      flight.phugoid_rms_m < 0.05 &&
      flight.sink_m_s < 1.1
    ) {
      return "The higher aspect ratio raised L/D above the homework dart, so this equilibrium glide carries farther.";
    }
    if (flight.sink_m_s > 2.0) {
      return "The arrival was a steep sink — trim toward the best-glide angle so the landing is a shallow descent.";
    }
    if (design.elevator_up_deg > 4.0 && maxAlpha > rad(14.0)) {
      return "Up-elevator raised the trim angle of attack — ease it off before the wing approaches stall.";
    }
    return "Lift, drag, and weight stay close to the equilibrium best glide — this is the long, steady path the point-mass model rewards.";
  }

  function scoreFlight(flight, design) {
    if (!design) {
      design = { name: flight.name };
    }
    var rangeRaw = RANGE_POINTS * (1.0 - Math.exp(-Math.max(0.0, flight.r[flight.r.length - 1]) / RANGE_SCALE_M));
    var timeRaw = DURATION_POINTS * (1.0 - Math.exp(-Math.max(0.0, flight.t[flight.t.length - 1]) / TIME_SCALE_S));
    var smooth = Math.exp(-flight.phugoid_rms_m / PHUGOID_SCALE_M);
    var stable = 1.0 - STALL_SCORE_WEIGHT * clamp(flight.stall_fraction, 0.0, 1.0);
    var stabilityRaw = STABILITY_POINTS * smooth * Math.max(0.0, stable);
    var excessSink = Math.max(0.0, flight.sink_m_s - SINK_REF_M_S);
    var landingRaw = LANDING_POINTS * Math.exp(-excessSink / SINK_SCALE_M_S);
    if (flight.terminated_by !== "ground") {
      landingRaw = Math.min(landingRaw, 8.0);
    }
    var split = splitPoints(
      [rangeRaw, timeRaw, stabilityRaw, landingRaw],
      [RANGE_POINTS, DURATION_POINTS, STABILITY_POINTS, LANDING_POINTS]
    );
    return {
      name: flight.name,
      total: split.total,
      range_points: split.parts[0],
      duration_points: split.parts[1],
      stability_points: split.parts[2],
      landing_points: split.parts[3],
      range_m: flight.r[flight.r.length - 1],
      duration_s: flight.t[flight.t.length - 1],
      feedback: feedbackFor(design, flight)
    };
  }

  function describe(design) {
    var pack = launchState(design);
    var glide = equilibriumLaunch(pack.design);
    return {
      name: pack.design.name,
      wing_area_m2: pack.design.wing_area_m2,
      aspect_ratio: pack.design.aspect_ratio,
      oswald_efficiency: pack.design.oswald_efficiency,
      cg_frac: pack.design.cg_frac,
      elevator_up_deg: pack.design.elevator_up_deg,
      wind_gust: pack.design.wind_gust,
      static_margin: pack.trim.staticMargin,
      attached: pack.trim.attached,
      use_pitch: pack.trim.usePitch,
      trim_alpha_deg: pack.trim.attached ? deg(pack.trim.alpha) : null,
      trim_cl: pack.trim.attached ? pack.trim.cl : null,
      trim_ld: pack.trim.attached ? pack.trim.ld : null,
      v0_m_s: pack.speed0,
      gamma0_deg: deg(pack.gamma0),
      glide_v_m_s: glide.speed,
      glide_gamma_deg: deg(glide.gamma)
    };
  }

  var PRESETS = {
    balanced: { name: "Balanced" },
    long_glide: { name: "Long Glide", aspect_ratio: 1.70, oswald_efficiency: 0.95 },
    nose_heavy: {
      name: "Nose-Heavy Dive",
      cg_frac: 0.08,
      elevator_up_deg: -4.0,
      v0_m_s: 3.60,
      gamma0_deg: 0.0
    },
    tail_heavy: {
      name: "Tail-Heavy Stall",
      cg_frac: 0.45,
      v0_m_s: 3.00,
      gamma0_deg: 5.0
    }
  };

  var PRESET_ORDER = ["long_glide", "nose_heavy", "tail_heavy", "balanced"];

  return {
    PRESETS: PRESETS,
    PRESET_ORDER: PRESET_ORDER,
    ALPHA_STALL_RAD: ALPHA_STALL_RAD,
    H_CG_DESIGN: H_CG_DESIGN,
    H_AC: H_AC,
    sanitize: sanitize,
    describe: describe,
    simulate: simulate,
    scoreFlight: scoreFlight,
    geometryEquilibrium: geometryEquilibrium,
    solveTrim: solveTrim,
    buildAero: buildAero,
    configFor: configFor
  };
});
