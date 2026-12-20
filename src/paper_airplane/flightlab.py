"""Interactive-lab design, trajectory, and score.

The force equations are Stengel's four-state point mass (Example 1.3-1).
Wing area, aspect ratio, and Oswald efficiency enter through the same
Helmbold lift slope and parabolic polar as the rest of the lab.

Center of gravity and elevator are a quasi-steady trim on that polar.
At the design CG (15% chord, 10% static margin) and zero extra elevator,
the trim coefficients are exactly CL* and CD*, so the baseline launch
reproduces the homework glide. A vertical gust is an upwash increment on
angle of attack. A steady headwind changes only the ground-speed range rate.

If the static margin drops below 4% chord, or the trim angle passes the
illustrative stall angle, the point-mass lock on alpha is no longer enough.
The lab then integrates a pitch equation, I_y q_dot = q_bar S c C_m, with
alpha_dot = q - gamma_dot, a stall break, and an aft shift of the center
of pressure. That branch is an extension; it is off for every homework case.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from paper_airplane.config import DEFAULT_CONFIG, Config

# Thin-airfoil aerodynamic center, fraction of mean chord from the leading edge.
H_AC = 0.25
# Design static margin. The built-in pitching moment balances CL* here.
KN_DESIGN = 0.10
H_CG_DESIGN = H_AC - KN_DESIGN
# Plain trailing-edge fold, chord fraction. Glauert flap theory.
FLAP_CHORD_FRACTION = 0.25
# Illustrative low-Reynolds stall, above the homework alpha* of about 9.8 deg.
# Stengel's example has no stall; the break is used only off the design trim.
ALPHA_STALL_RAD = math.radians(16.0)
STALL_BLEND_RAD = math.radians(4.0)
# Extra profile drag of an elevator deflection away from the design fold, per rad^2.
# Induced drag of the flap lift is already in the parabolic polar.
CD_DELTA2 = 0.15
# Hoerner flat-plate normal-force factor in the separated blend.
FLAT_PLATE_CD = 1.28
# How far the center of pressure moves aft, in chord fractions, when fully separated.
CP_AFT_SHIFT = 0.22
# Below this static margin the attached trim is not used; pitch is integrated.
KN_PITCH = 0.04
# Radius of gyration as a fraction of the mean chord. Illustrative wing value.
RADIUS_GYRATION_CHORD = 0.28
# Pitch-damping derivative, per radian of (q c / 2V). Illustrative.
CM_Q = -0.35
# Optional wind toggle: steady headwind, plus one 1-cosine vertical gust.
HEADWIND_M_S = 0.45
GUST_START_S = 0.40
GUST_DURATION_S = 0.70
GUST_PEAK_M_S = 0.32

DT_S = 0.001
OUTPUT_DT_S = 0.02
HORIZON_S = 20.0
V_MIN_M_S = 0.05

# Slider limits. Values outside them are clamped so the page and the tests agree.
S_MIN = 0.010
S_MAX = 0.030
AR_MIN = 0.50
AR_MAX = 2.40
E_MIN = 0.60
E_MAX = 1.00
CG_MIN = 0.02
CG_MAX = 0.55
ELEV_MIN_DEG = -12.0
ELEV_MAX_DEG = 12.0
V_MIN_LAUNCH = 1.0
V_MAX_LAUNCH = 12.0
GAMMA_MIN_DEG = -40.0
GAMMA_MAX_DEG = 50.0

RANGE_POINTS = 35.0
DURATION_POINTS = 20.0
STABILITY_POINTS = 25.0
LANDING_POINTS = 20.0
RANGE_SCALE_M = 6.5
TIME_SCALE_S = 3.2
PHUGOID_SCALE_M = 0.16
STALL_SCORE_WEIGHT = 0.88
SINK_REF_M_S = 0.72
SINK_SCALE_M_S = 1.05


@dataclass(frozen=True)
class Design:
    """One paper-airplane design and the throw that launches it.

    ``v0_m_s`` and ``gamma0_deg`` left as None mean the geometry's own
    equilibrium glide, V* and gamma*. Elevator is trailing-edge up, degrees,
    measured from the fold that trims the homework (L/D)max.
    """

    wing_area_m2: float = 0.017
    aspect_ratio: float = 0.86
    oswald_efficiency: float = 0.9
    cg_frac: float = H_CG_DESIGN
    elevator_up_deg: float = 0.0
    v0_m_s: float | None = None
    gamma0_deg: float | None = None
    wind_gust: bool = False
    name: str = "Custom"


@dataclass(frozen=True)
class Aero:
    cla: float
    epsilon: float
    cl_star: float
    cd_star: float
    alpha_star: float
    cl_delta: float
    cm_delta: float
    cd0: float
    chord_m: float
    iy: float


@dataclass(frozen=True)
class Trim:
    cl: float
    cd: float
    alpha: float
    static_margin: float
    ddelta: float
    attached: bool
    use_pitch: bool
    ld: float


@dataclass(frozen=True)
class Flight:
    """A sampled physical flight. Angles are radians."""

    name: str
    t: tuple[float, ...]
    v: tuple[float, ...]
    gamma: tuple[float, ...]
    h: tuple[float, ...]
    r: tuple[float, ...]
    alpha: tuple[float, ...]
    stalled: tuple[int, ...]
    terminated_by: str
    mode: str
    stall_fraction: float
    phugoid_rms_m: float
    sink_m_s: float
    trim_alpha: float
    trim_cl: float
    trim_cd: float
    trim_ld: float
    static_margin: float
    attached: bool
    v0_m_s: float
    gamma0_rad: float
    v_star_m_s: float
    gamma_star_rad: float


@dataclass(frozen=True)
class FlightScore:
    name: str
    total: int
    range_points: int
    duration_points: int
    stability_points: int
    landing_points: int
    range_m: float
    duration_s: float
    feedback: str


def _clamp(value: float, low: float, high: float) -> float:
    return low if value < low else high if value > high else value


def sanitize(design: Design) -> Design:
    """Pull a design onto the slider rectangle. In-range presets are unchanged."""
    return replace(
        design,
        wing_area_m2=_clamp(design.wing_area_m2, S_MIN, S_MAX),
        aspect_ratio=_clamp(design.aspect_ratio, AR_MIN, AR_MAX),
        oswald_efficiency=_clamp(design.oswald_efficiency, E_MIN, E_MAX),
        cg_frac=_clamp(design.cg_frac, CG_MIN, CG_MAX),
        elevator_up_deg=_clamp(design.elevator_up_deg, ELEV_MIN_DEG, ELEV_MAX_DEG),
    )


def config_for(design: Design) -> Config:
    """Homework config with this design's wing geometry."""
    design = sanitize(design)
    return replace(
        DEFAULT_CONFIG,
        wing_area_m2=design.wing_area_m2,
        aspect_ratio=design.aspect_ratio,
        oswald_efficiency=design.oswald_efficiency,
    )


def _flap_derivatives(cla: float) -> tuple[float, float]:
    """Finite-wing plain-flap derivatives from Glauert, scaled by CLa / 2pi.

    Hinge at x_h = 1 - E. cos(theta_h) = 2E - 1.
    tau = 1 - (theta_h - sin theta_h) / pi, so CL_delta = tau CLa.
    Cm_delta about the quarter chord is the 2D value times the same scale.
    """
    chord_fraction = FLAP_CHORD_FRACTION
    theta_h = math.acos(2.0 * chord_fraction - 1.0)
    tau = 1.0 - (theta_h - math.sin(theta_h)) / math.pi
    cm_delta_2d = -0.5 * math.sin(theta_h) * (1.0 - math.cos(theta_h))
    scale = cla / (2.0 * math.pi)
    return tau * cla, cm_delta_2d * scale


def build_aero(config: Config | None = None) -> Aero:
    """Helmbold polar plus the plain-flap derivatives for one geometry."""
    cfg = DEFAULT_CONFIG if config is None else config
    pi_hw = cfg.pi_homework
    aspect = cfg.aspect_ratio
    cla = pi_hw * aspect / (1.0 + math.sqrt(1.0 + (aspect / 2.0) ** 2))
    eps = 1.0 / (pi_hw * cfg.oswald_efficiency * aspect)
    cl = math.sqrt(cfg.cd0 / eps)
    cd = cfg.cd0 + eps * cl * cl
    alpha = cl / cla
    cl_delta, cm_delta = _flap_derivatives(cla)
    chord = math.sqrt(cfg.wing_area_m2 / aspect)
    iy = cfg.mass_kg * (RADIUS_GYRATION_CHORD * chord) ** 2
    return Aero(cla, eps, cl, cd, alpha, cl_delta, cm_delta, cfg.cd0, chord, iy)


def solve_trim(design: Design, aero: Aero | None = None) -> Trim:
    """Moment balance about the CG. Positive elevator_up_deg is trailing-edge up.

    Cm = CL* Kn_design + Cm_delta * delta_down + CL * (h_cg - h_ac) = 0
    on the linear polar. Delta_down is the trailing-edge-down increment.
    """
    design = sanitize(design)
    if aero is None:
        aero = build_aero(config_for(design))
    ddelta = -math.radians(design.elevator_up_deg)
    margin = H_AC - design.cg_frac
    if margin < 1.0e-4:
        return Trim(
            cl=aero.cl_star,
            cd=aero.cd_star,
            alpha=aero.alpha_star,
            static_margin=margin,
            ddelta=ddelta,
            attached=False,
            use_pitch=True,
            ld=aero.cl_star / aero.cd_star,
        )
    cl = (aero.cl_star * KN_DESIGN + aero.cm_delta * ddelta) / margin
    alpha = aero.alpha_star + (cl - aero.cl_star - aero.cl_delta * ddelta) / aero.cla
    cd = aero.cd0 + aero.epsilon * cl * cl + CD_DELTA2 * ddelta * ddelta
    attached = margin >= KN_PITCH and alpha <= ALPHA_STALL_RAD and cl > 0.0
    ld = cl / cd if cd > 0.0 else 0.0
    return Trim(cl, cd, alpha, margin, ddelta, attached, not attached, ld)


def _vertical_balance_speed(cl: float, cd: float, config: Config) -> float:
    gamma = -math.atan(cd / cl)
    denom = config.density_kg_m3 * config.wing_area_m2 * (
        cl * math.cos(gamma) - cd * math.sin(gamma)
    )
    return math.sqrt(2.0 * config.mass_kg * config.gravity_m_s2 / denom)


def equilibrium_launch(design: Design) -> tuple[float, float]:
    """Airspeed and flight-path angle of the attached trim glide.

    Falls back to the geometry's (L/D)max equilibrium when the trim is not attached.
    Angles returned in radians for the flight-path angle.
    """
    design = sanitize(design)
    cfg = config_for(design)
    aero = build_aero(cfg)
    trim = solve_trim(design, aero)
    if trim.attached and trim.cl > 0.02 and trim.cd > 0.0:
        gamma = -math.atan(trim.cd / trim.cl)
        speed = _vertical_balance_speed(trim.cl, trim.cd, cfg)
        return speed, gamma
    gamma = -math.atan(aero.cd_star / aero.cl_star)
    return _vertical_balance_speed(aero.cl_star, aero.cd_star, cfg), gamma


def geometry_equilibrium(design: Design) -> tuple[float, float]:
    """V* and gamma* of the homework polar for this wing, ignoring CG and elevator."""
    cfg = config_for(design)
    aero = build_aero(cfg)
    gamma = -math.atan(aero.cd_star / aero.cl_star)
    return _vertical_balance_speed(aero.cl_star, aero.cd_star, cfg), gamma


def _launch_state(design: Design) -> tuple[Design, Config, Aero, Trim, float, float]:
    design = sanitize(design)
    cfg = config_for(design)
    aero = build_aero(cfg)
    trim = solve_trim(design, aero)
    if design.v0_m_s is None or design.gamma0_deg is None:
        speed_star, gamma_star = geometry_equilibrium(design)
    else:
        speed_star, gamma_star = design.v0_m_s, math.radians(design.gamma0_deg)
    if design.v0_m_s is None:
        speed0 = speed_star
    else:
        speed0 = design.v0_m_s
    if design.gamma0_deg is None:
        gamma0 = gamma_star
    else:
        gamma0 = math.radians(design.gamma0_deg)
    speed0 = _clamp(speed0, V_MIN_LAUNCH, V_MAX_LAUNCH)
    gamma0 = _clamp(gamma0, math.radians(GAMMA_MIN_DEG), math.radians(GAMMA_MAX_DEG))
    return design, cfg, aero, trim, speed0, gamma0


def _upwash(time_s: float, enabled: bool) -> float:
    if not enabled:
        return 0.0
    if time_s < GUST_START_S or time_s > GUST_START_S + GUST_DURATION_S:
        return 0.0
    phase = (time_s - GUST_START_S) / GUST_DURATION_S
    return 0.5 * GUST_PEAK_M_S * (1.0 - math.cos(2.0 * math.pi * phase))


def _smoothstep(x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    return x * x * (3.0 - 2.0 * x)


def aero_at(alpha: float, ddelta: float, h_cg: float, aero: Aero) -> tuple[float, float, float, float]:
    """CL, CD, Cm, and the stall blend weight at one angle of attack.

    Below the stall angle the lift and drag are the linear polar, so the
    design trim returns CL* and CD* with a zero gust. Above it, the section
    blends toward a flat plate and the center of pressure moves aft.
    """
    cl_lin = aero.cl_star + aero.cla * (alpha - aero.alpha_star) + aero.cl_delta * ddelta
    cd_lin = aero.cd0 + aero.epsilon * cl_lin * cl_lin + CD_DELTA2 * ddelta * ddelta
    weight = _smoothstep((abs(alpha) - ALPHA_STALL_RAD) / STALL_BLEND_RAD)
    cl_plate = math.sin(2.0 * alpha)
    cd_plate = FLAT_PLATE_CD * math.sin(alpha) ** 2 + aero.cd0
    cl = (1.0 - weight) * cl_lin + weight * cl_plate
    cd = (1.0 - weight) * cd_lin + weight * cd_plate
    h_cp = H_AC + CP_AFT_SHIFT * weight
    normal = cl * math.cos(alpha) + cd * math.sin(alpha)
    cm = aero.cl_star * KN_DESIGN + aero.cm_delta * ddelta + normal * (h_cg - h_cp)
    return cl, cd, cm, weight


def _point_mass_deriv(
    state: list[float],
    time_s: float,
    design: Design,
    config: Config,
    aero: Aero,
    trim: Trim,
) -> list[float]:
    airspeed = state[0]
    gamma = state[1]
    if airspeed < V_MIN_M_S:
        return [0.0, 0.0, 0.0, 0.0]
    alpha = trim.alpha + math.atan2(_upwash(time_s, design.wind_gust), airspeed)
    cl, cd, _cm, _weight = aero_at(alpha, trim.ddelta, design.cg_frac, aero)
    dynamic = 0.5 * config.density_kg_m3 * airspeed * airspeed
    mass = config.mass_kg
    gravity = config.gravity_m_s2
    area = config.wing_area_m2
    d_airspeed = (-cd * dynamic * area - mass * gravity * math.sin(gamma)) / mass
    d_gamma = (cl * dynamic * area - mass * gravity * math.cos(gamma)) / (mass * airspeed)
    d_altitude = airspeed * math.sin(gamma)
    wind = -HEADWIND_M_S if design.wind_gust else 0.0
    d_range = airspeed * math.cos(gamma) + wind
    return [d_airspeed, d_gamma, d_altitude, d_range]


def _pitch_deriv(
    state: list[float],
    time_s: float,
    design: Design,
    config: Config,
    aero: Aero,
    trim: Trim,
) -> list[float]:
    airspeed = state[0]
    gamma = state[1]
    alpha = state[4]
    pitch_rate = state[5]
    if airspeed < V_MIN_M_S:
        return [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    alpha_eff = alpha + math.atan2(_upwash(time_s, design.wind_gust), airspeed)
    cl, cd, cm, _weight = aero_at(alpha_eff, trim.ddelta, design.cg_frac, aero)
    dynamic = 0.5 * config.density_kg_m3 * airspeed * airspeed
    mass = config.mass_kg
    gravity = config.gravity_m_s2
    area = config.wing_area_m2
    d_airspeed = (-cd * dynamic * area - mass * gravity * math.sin(gamma)) / mass
    d_gamma = (cl * dynamic * area - mass * gravity * math.cos(gamma)) / (mass * airspeed)
    d_altitude = airspeed * math.sin(gamma)
    wind = -HEADWIND_M_S if design.wind_gust else 0.0
    d_range = airspeed * math.cos(gamma) + wind
    cm_damped = cm + CM_Q * (pitch_rate * aero.chord_m) / (2.0 * airspeed)
    d_alpha = pitch_rate - d_gamma
    d_pitch = (dynamic * area * aero.chord_m * cm_damped) / aero.iy
    return [d_airspeed, d_gamma, d_altitude, d_range, d_alpha, d_pitch]


def _scale_add(state: list[float], rate: list[float], factor: float) -> list[float]:
    return [state[i] + factor * rate[i] for i in range(len(state))]


def _rk4(state: list[float], time_s: float, dt: float, deriv) -> list[float]:
    k1 = deriv(state, time_s)
    k2 = deriv(_scale_add(state, k1, 0.5 * dt), time_s + 0.5 * dt)
    k3 = deriv(_scale_add(state, k2, 0.5 * dt), time_s + 0.5 * dt)
    k4 = deriv(_scale_add(state, k3, dt), time_s + dt)
    step = dt / 6.0
    return [
        state[i] + step * (k1[i] + 2.0 * k2[i] + 2.0 * k3[i] + k4[i]) for i in range(len(state))
    ]


def _alpha_of(state: list[float], time_s: float, design: Design, trim: Trim, pitch: bool) -> float:
    airspeed = state[0] if state[0] > 0.2 else 0.2
    bump = math.atan2(_upwash(time_s, design.wind_gust), airspeed)
    if pitch:
        return state[4] + bump
    return trim.alpha + bump


def _wrap_pi(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def phugoid_rms(time_s: tuple[float, ...] | list[float], altitude: tuple[float, ...] | list[float]) -> float:
    """RMS altitude departure from the straight line between the endpoints.

    A steady glide, including a steep but steady dive, is one smooth curve.
    That residual is not a phugoid. The value is kept only when the residual
    turns back at least twice, which is the exchange of height and speed.
    """
    count = len(time_s)
    if count < 4:
        return 0.0
    span = time_s[-1] - time_s[0]
    if span < 1.0e-6:
        return 0.0
    start = altitude[0]
    finish = altitude[-1]
    residual = []
    acc = 0.0
    for index in range(count):
        frac = (time_s[index] - time_s[0]) / span
        line = start + (finish - start) * frac
        delta = altitude[index] - line
        residual.append(delta)
        acc += delta * delta
    turns = 0
    previous = residual[1] - residual[0]
    for index in range(1, count - 1):
        slope = residual[index + 1] - residual[index]
        if previous * slope < 0.0 and abs(residual[index]) > 0.02:
            turns += 1
        if slope != 0.0:
            previous = slope
    if turns < 2:
        return 0.0
    return math.sqrt(acc / count)


def simulate(design: Design, *, dt: float = DT_S, output_dt: float = OUTPUT_DT_S) -> Flight:
    """Physical flight. Stops at the downward crossing of h = 0."""
    design, cfg, aero, trim, speed0, gamma0 = _launch_state(design)
    pitch = trim.use_pitch
    if pitch:
        state = [speed0, gamma0, cfg.h0_m, cfg.r0_m, aero.alpha_star, 0.0]
        deriv = lambda y, time_s: _pitch_deriv(y, time_s, design, cfg, aero, trim)
    else:
        state = [speed0, gamma0, cfg.h0_m, cfg.r0_m]
        deriv = lambda y, time_s: _point_mass_deriv(y, time_s, design, cfg, aero, trim)

    times: list[float] = []
    samples: list[list[float]] = []
    alphas: list[float] = []
    stalls: list[int] = []

    def push(time_s: float, y: list[float]) -> None:
        alpha = _alpha_of(y, time_s, design, trim, pitch)
        stalled = 1 if alpha >= ALPHA_STALL_RAD else 0
        if times and abs(times[-1] - time_s) < 1.0e-8:
            samples[-1] = list(y)
            alphas[-1] = alpha
            stalls[-1] = stalled
            times[-1] = time_s
            return
        times.append(time_s)
        samples.append(list(y))
        alphas.append(alpha)
        stalls.append(stalled)

    push(0.0, state)
    time_s = 0.0
    mark = 1
    terminated = "horizon"
    steps = int(math.ceil(HORIZON_S / dt))
    for _ in range(steps):
        if state[0] < V_MIN_M_S:
            terminated = "speed"
            break
        nxt = _rk4(state, time_s, dt, deriv)
        t_next = time_s + dt
        if state[2] > 0.0 and nxt[2] <= 0.0:
            denom = state[2] - nxt[2]
            frac = state[2] / denom if denom != 0.0 else 1.0
            hit = [state[i] + frac * (nxt[i] - state[i]) for i in range(len(state))]
            hit[2] = 0.0
            time_s = time_s + frac * dt
            state = hit
            terminated = "ground"
            push(time_s, state)
            break
        state = nxt
        time_s = t_next
        if time_s + 1.0e-9 >= mark * output_dt:
            push(time_s, state)
            while mark * output_dt <= time_s + 1.0e-9:
                mark += 1
    else:
        push(time_s, state)

    v = tuple(sample[0] for sample in samples)
    gamma = tuple(sample[1] for sample in samples)
    altitude = tuple(sample[2] for sample in samples)
    distance = tuple(sample[3] for sample in samples)
    alpha_samples = tuple(alphas)
    stall_samples = tuple(stalls)
    stall_fraction = sum(stall_samples) / len(stall_samples)
    gamma_end = _wrap_pi(gamma[-1])
    sink = max(0.0, -v[-1] * math.sin(gamma_end))
    speed_star, path_star = geometry_equilibrium(design)
    return Flight(
        name=design.name,
        t=tuple(times),
        v=v,
        gamma=gamma,
        h=altitude,
        r=distance,
        alpha=alpha_samples,
        stalled=stall_samples,
        terminated_by=terminated,
        mode="pitch" if pitch else "point-mass",
        stall_fraction=stall_fraction,
        phugoid_rms_m=phugoid_rms(times, altitude),
        sink_m_s=sink,
        trim_alpha=trim.alpha,
        trim_cl=trim.cl,
        trim_cd=trim.cd,
        trim_ld=trim.ld,
        static_margin=trim.static_margin,
        attached=trim.attached,
        v0_m_s=speed0,
        gamma0_rad=gamma0,
        v_star_m_s=speed_star,
        gamma_star_rad=path_star,
    )


def _round_half_up(value: float) -> int:
    """Half away from zero. Shared with the web lab so a .5 total does not depend on the runtime."""
    if value >= 0.0:
        return int(math.floor(value + 0.5))
    return -int(math.floor(-value + 0.5))


def _split_points(raw: list[float], caps: list[float]) -> tuple[list[int], int]:
    """Largest-remainder rounding so the four integer parts sum to the rounded total."""
    bounded = [min(max(0.0, value), cap) for value, cap in zip(raw, caps)]
    total = _round_half_up(sum(bounded))
    floors = [int(math.floor(value)) for value in bounded]
    leftover = total - sum(floors)
    order = sorted(range(len(bounded)), key=lambda index: (-(bounded[index] - floors[index]), index))
    parts = floors[:]
    cursor = 0
    while leftover > 0 and cursor < 16:
        index = order[cursor % len(parts)]
        if parts[index] < int(caps[index]):
            parts[index] += 1
            leftover -= 1
        cursor += 1
    return parts, sum(parts)


def feedback_for(design: Design, flight: Flight) -> str:
    """One sentence on what this run's trim and throw did to the path."""
    design = sanitize(design)
    gamma_end = _wrap_pi(flight.gamma[-1])
    steep = gamma_end < math.radians(-16.0)
    if flight.stall_fraction > 0.15 and design.cg_frac > H_CG_DESIGN + 0.02:
        return (
            "Tail-heavy CG caused stall and a wandering path — try moving the CG slightly forward."
        )
    if design.cg_frac < H_CG_DESIGN - 0.02 and steep:
        return (
            "Nose-heavy trim caused an early dive — add a little up-elevator or move the CG aft."
        )
    if design.elevator_up_deg < -2.0 and steep:
        return "Down-elevator cut the trim lift and the dart dove early — add a little up-elevator trim."
    if max(flight.gamma) > math.radians(180.0):
        return (
            "Launch speed was far above V*, so excess lift looped the path — a slower throw stays on a glide."
        )
    if design.wind_gust and (flight.phugoid_rms_m > 0.03 or flight.stall_fraction > 0.02):
        return (
            "The gust and headwind knocked the dart off its glide — trim back toward V* "
            "or turn the wind off to see the steady path."
        )
    if flight.phugoid_rms_m > 0.045 and flight.stall_fraction < 0.05:
        return (
            "The launch sat off the equilibrium glide, so a phugoid traded height and speed — "
            "launch closer to V* and the trim flight-path angle."
        )
    if (
        design.aspect_ratio > DEFAULT_CONFIG.aspect_ratio + 0.2
        and flight.stall_fraction < 0.02
        and flight.phugoid_rms_m < 0.05
        and flight.sink_m_s < 1.1
    ):
        return (
            "The higher aspect ratio raised L/D above the homework dart, so this equilibrium glide carries farther."
        )
    if flight.sink_m_s > 2.0:
        return (
            "The arrival was a steep sink — trim toward the best-glide angle so the landing is a shallow descent."
        )
    if design.elevator_up_deg > 4.0 and max(flight.alpha) > math.radians(14.0):
        return "Up-elevator raised the trim angle of attack — ease it off before the wing approaches stall."
    return (
        "Lift, drag, and weight stay close to the equilibrium best glide — "
        "this is the long, steady path the point-mass model rewards."
    )


def score_flight(flight: Flight, design: Design | None = None) -> FlightScore:
    """Range, duration, stability, and landing, summed out of 100.

    Stability penalizes a phugoid residual and time spent past the stall angle.
    Landing penalizes downward speed above the best-glide sink.
    """
    if design is None:
        design = Design(name=flight.name)
    range_raw = RANGE_POINTS * (1.0 - math.exp(-max(0.0, flight.r[-1]) / RANGE_SCALE_M))
    time_raw = DURATION_POINTS * (1.0 - math.exp(-max(0.0, flight.t[-1]) / TIME_SCALE_S))
    smooth = math.exp(-flight.phugoid_rms_m / PHUGOID_SCALE_M)
    stable = 1.0 - STALL_SCORE_WEIGHT * _clamp(flight.stall_fraction, 0.0, 1.0)
    stability_raw = STABILITY_POINTS * smooth * max(0.0, stable)
    excess_sink = max(0.0, flight.sink_m_s - SINK_REF_M_S)
    landing_raw = LANDING_POINTS * math.exp(-excess_sink / SINK_SCALE_M_S)
    if flight.terminated_by != "ground":
        landing_raw = min(landing_raw, 8.0)
    parts, total = _split_points(
        [range_raw, time_raw, stability_raw, landing_raw],
        [RANGE_POINTS, DURATION_POINTS, STABILITY_POINTS, LANDING_POINTS],
    )
    return FlightScore(
        name=flight.name,
        total=total,
        range_points=parts[0],
        duration_points=parts[1],
        stability_points=parts[2],
        landing_points=parts[3],
        range_m=flight.r[-1],
        duration_s=flight.t[-1],
        feedback=feedback_for(design, flight),
    )


def describe(design: Design) -> dict[str, float | str | bool | None]:
    """Numbers the web lab shows before launch. Angles in degrees."""
    design, _cfg, _aero, trim, speed0, gamma0 = _launch_state(design)
    glide_speed, glide_gamma = equilibrium_launch(design)
    return {
        "name": design.name,
        "wing_area_m2": design.wing_area_m2,
        "aspect_ratio": design.aspect_ratio,
        "oswald_efficiency": design.oswald_efficiency,
        "cg_frac": design.cg_frac,
        "elevator_up_deg": design.elevator_up_deg,
        "wind_gust": design.wind_gust,
        "static_margin": trim.static_margin,
        "attached": trim.attached,
        "use_pitch": trim.use_pitch,
        "trim_alpha_deg": math.degrees(trim.alpha) if trim.attached else None,
        "trim_cl": trim.cl if trim.attached else None,
        "trim_ld": trim.ld if trim.attached else None,
        "v0_m_s": speed0,
        "gamma0_deg": math.degrees(gamma0),
        "glide_v_m_s": glide_speed,
        "glide_gamma_deg": math.degrees(glide_gamma),
    }


BALANCED = Design(name="Balanced")
LONG_GLIDE = Design(name="Long Glide", aspect_ratio=1.70, oswald_efficiency=0.95)
NOSE_HEAVY = Design(
    name="Nose-Heavy Dive",
    cg_frac=0.08,
    elevator_up_deg=-4.0,
    v0_m_s=3.60,
    gamma0_deg=0.0,
)
TAIL_HEAVY = Design(
    name="Tail-Heavy Stall",
    cg_frac=0.45,
    v0_m_s=3.00,
    gamma0_deg=5.0,
)

PRESETS: dict[str, Design] = {
    "balanced": BALANCED,
    "long_glide": LONG_GLIDE,
    "nose_heavy": NOSE_HEAVY,
    "tail_heavy": TAIL_HEAVY,
}

PRESET_ORDER: tuple[str, ...] = ("long_glide", "nose_heavy", "tail_heavy", "balanced")


def format_score_report() -> str:
    """Plain-text scores for the four web-lab presets."""
    lines: list[str] = []
    for key in PRESET_ORDER:
        design = PRESETS[key]
        flight = simulate(design)
        score = score_flight(flight, design)
        lines.append(
            f"{score.name}: {score.total}/100  "
            f"range {score.range_m:.2f} m ({score.range_points})  "
            f"time {score.duration_s:.2f} s ({score.duration_points})  "
            f"stability {score.stability_points}  "
            f"landing {score.landing_points}"
        )
        lines.append(f"  {score.feedback}")
    return "\n".join(lines)
