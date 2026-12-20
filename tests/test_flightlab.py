"""Web-lab trim, scores, and agreement with the homework point mass and the page."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
import pytest

from paper_airplane.aero import cd_star, cl_star, ld_max
from paper_airplane.config import DEFAULT_CONFIG
from paper_airplane.dynamics import rhs
from paper_airplane.equilibrium import alpha_star_rad, gamma_star_rad, v_star
from paper_airplane.flightlab import (
    BALANCED,
    PRESETS,
    aero_at,
    build_aero,
    config_for,
    describe,
    feedback_for,
    format_score_report,
    geometry_equilibrium,
    score_flight,
    simulate,
    solve_trim,
)
from paper_airplane.flightlab import Design
from paper_airplane.simulation import integrate_physical

ROOT = Path(__file__).resolve().parents[1]


def test_design_trim_is_the_homework_polar() -> None:
    aero = build_aero()
    trim = solve_trim(BALANCED, aero)
    assert trim.attached
    assert trim.cl == pytest.approx(cl_star())
    assert trim.cd == pytest.approx(cd_star())
    assert trim.alpha == pytest.approx(alpha_star_rad())
    assert trim.ld == pytest.approx(ld_max())
    assert aero_at(trim.alpha, 0.0, BALANCED.cg_frac, aero)[:2] == pytest.approx((cl_star(), cd_star()))


def test_point_mass_matches_the_stengel_right_hand_side() -> None:
    from paper_airplane.flightlab import _point_mass_deriv

    aero = build_aero()
    trim = solve_trim(BALANCED, aero)
    samples = (
        [v_star(), gamma_star_rad(), 2.0, 0.0],
        [5.0, 0.2, 1.5, 3.0],
        [10.65, -0.4, 0.4, 8.0],
    )
    for state in samples:
        got = _point_mass_deriv(state, 0.0, BALANCED, DEFAULT_CONFIG, aero, trim)
        expect = rhs(0.0, np.array(state, dtype=np.float64))
        assert got == pytest.approx(expect, abs=1e-12)


def test_balanced_landing_matches_physical_case_a() -> None:
    flight = simulate(BALANCED)
    assert flight.mode == "point-mass"
    assert flight.terminated_by == "ground"
    assert flight.t[-1] == pytest.approx(3.15724430361, abs=1e-6)
    assert flight.r[-1] == pytest.approx(11.02631445225, abs=1e-6)
    assert flight.h[-1] == 0.0
    reference = integrate_physical(v_star(), gamma_star_rad())
    assert flight.t[-1] == pytest.approx(reference.t[-1], abs=1e-6)
    assert flight.r[-1] == pytest.approx(reference.r[-1], abs=1e-6)


def test_long_glide_is_the_same_integrator_on_a_higher_aspect_ratio() -> None:
    design = PRESETS["long_glide"]
    speed, glide = geometry_equilibrium(design)
    flight = simulate(design)
    reference = integrate_physical(speed, glide, config=config_for(design))
    assert flight.mode == "point-mass"
    assert flight.trim_ld == pytest.approx(ld_max(config_for(design)))
    assert flight.r[-1] == pytest.approx(reference.r[-1], abs=1e-6)
    assert flight.r[-1] > simulate(BALANCED).r[-1]


def test_level_throw_stays_with_scipy_case_b() -> None:
    design = Design(name="Level", v0_m_s=v_star(), gamma0_deg=0.0)
    flight = simulate(design)
    reference = integrate_physical(v_star(), 0.0)
    assert flight.t[-1] == pytest.approx(reference.t[-1], abs=1e-5)
    assert flight.r[-1] == pytest.approx(reference.r[-1], abs=1e-5)
    assert flight.phugoid_rms_m > 0.04


def test_cg_and_elevator_move_the_trim_the_right_way() -> None:
    base = solve_trim(BALANCED)
    nose = solve_trim(Design(cg_frac=0.08, elevator_up_deg=-4.0))
    tail = solve_trim(Design(cg_frac=0.20))
    up = solve_trim(Design(elevator_up_deg=6.0))
    assert nose.cl < base.cl
    assert nose.alpha < base.alpha
    assert tail.alpha > base.alpha
    assert up.cl > base.cl
    wider = solve_trim(Design(aspect_ratio=1.70, oswald_efficiency=0.95))
    assert wider.ld > base.ld


def test_preset_scores_and_tips() -> None:
    expected = {
        "balanced": (86, "equilibrium best glide"),
        "long_glide": (93, "aspect ratio"),
        "nose_heavy": (45, "Nose-heavy"),
        "tail_heavy": (16, "Tail-heavy"),
    }
    for key, (total, phrase) in expected.items():
        design = PRESETS[key]
        flight = simulate(design)
        score = score_flight(flight, design)
        assert score.total == total
        assert score.range_points + score.duration_points + score.stability_points + score.landing_points == total
        assert phrase in score.feedback
        assert 0 <= score.total <= 100
    nose = score_flight(simulate(PRESETS["nose_heavy"]), PRESETS["nose_heavy"])
    balanced = score_flight(simulate(PRESETS["balanced"]), PRESETS["balanced"])
    assert nose.landing_points < balanced.landing_points
    assert nose.range_m < balanced.range_m
    tail = simulate(PRESETS["tail_heavy"])
    assert tail.mode == "pitch"
    assert tail.stall_fraction > 0.5
    level = Design(name="Level", v0_m_s=v_star(), gamma0_deg=0.0)
    level_flight = simulate(level)
    level_score = score_flight(level_flight, level)
    assert level_score.stability_points < balanced.stability_points
    assert "phugoid" in level_score.feedback
    gust = simulate(Design(name="Gust", wind_gust=True))
    calm = simulate(BALANCED)
    assert gust.r[-1] < calm.r[-1]
    assert "gust" in feedback_for(Design(name="Gust", wind_gust=True), gust).lower()


def test_score_command_prints_the_presets_without_opening_the_window(capsys: pytest.CaptureFixture[str]) -> None:
    from paper_airplane.__main__ import main

    assert main(["--score"]) == 0
    out = capsys.readouterr().out
    assert "Balanced: 86/100" in out
    assert "Long Glide: 93/100" in out
    assert "Nose-Heavy Dive: 45/100" in out
    assert "Tail-Heavy Stall: 16/100" in out
    help_text = subprocess.run(
        ["python3", "-m", "paper_airplane", "--help"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "--reference-plots" in help_text
    assert "--heatmap" in help_text
    assert format_score_report().splitlines()[0].startswith("Long Glide:")


def test_page_matches_python_on_the_baseline_presets() -> None:
    script = r"""
const sim = require("./docs/sim.js");
const keys = ["balanced", "long_glide", "nose_heavy", "tail_heavy"];
const out = {};
for (const key of keys) {
  const design = sim.PRESETS[key];
  const flight = sim.simulate(design);
  out[key] = {
    t: flight.t, v: flight.v, gamma: flight.gamma, h: flight.h, r: flight.r, alpha: flight.alpha,
    mode: flight.mode, terminated_by: flight.terminated_by,
    score: sim.scoreFlight(flight, design),
    describe: sim.describe(design)
  };
}
const levelDesign = { name: "Level", v0_m_s: sim.geometryEquilibrium(sim.PRESETS.balanced).speed, gamma0_deg: 0 };
const level = sim.simulate(levelDesign);
out.level = { score: sim.scoreFlight(level, levelDesign), r: level.r.at(-1), t: level.t.at(-1) };
const gustDesign = { name: "Gust", wind_gust: true };
const gust = sim.simulate(gustDesign);
out.gust = { score: sim.scoreFlight(gust, gustDesign), r: gust.r.at(-1) };
console.log(JSON.stringify(out));
"""
    node = subprocess.run(["node", "-e", script], cwd=ROOT, check=True, capture_output=True, text=True)
    page = json.loads(node.stdout)
    for key in ("balanced", "long_glide", "nose_heavy", "tail_heavy"):
        flight = simulate(PRESETS[key])
        score = score_flight(flight, PRESETS[key])
        got = page[key]
        assert got["mode"] == flight.mode
        assert got["terminated_by"] == flight.terminated_by
        assert len(got["t"]) == len(flight.t)
        for name in ("t", "v", "gamma", "h", "r", "alpha"):
            assert got[name] == pytest.approx(getattr(flight, name), abs=1e-8)
        assert got["score"]["total"] == score.total
        assert got["score"]["feedback"] == score.feedback
        info = describe(PRESETS[key])
        for field, value in info.items():
            if isinstance(value, float):
                assert got["describe"][field] == pytest.approx(value, abs=1e-9)
            else:
                assert got["describe"][field] == value
    level = Design(name="Level", v0_m_s=v_star(), gamma0_deg=0.0)
    level_flight = simulate(level)
    assert page["level"]["score"]["total"] == score_flight(level_flight, level).total
    assert page["level"]["r"] == pytest.approx(level_flight.r[-1], abs=1e-8)
    gust = simulate(Design(name="Gust", wind_gust=True))
    assert page["gust"]["r"] == pytest.approx(gust.r[-1], abs=1e-8)
    assert page["gust"]["score"]["feedback"] == score_flight(gust, Design(name="Gust", wind_gust=True)).feedback


def test_describe_reports_a_finite_glide_speed() -> None:
    info = describe(PRESETS["long_glide"])
    assert math.isfinite(info["glide_v_m_s"])
    assert info["attached"] is True
