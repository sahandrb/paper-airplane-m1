# Paper Airplane Flight Lab

[![Tests](https://github.com/sahandrb/paper-airplane-m1/actions/workflows/tests.yml/badge.svg)](https://github.com/sahandrb/paper-airplane-m1/actions/workflows/tests.yml)

Designed and built by **Sahand Ranjbaripour** · Advanced Flight Dynamics project (Dr. M. A. Amiri Atashgah), University of Tehran

A 2D, side-view engineering lab for the point-mass paper airplane in Robert F. Stengel, *Flight Dynamics* (2005), Example 1.3-1. It reproduces the professor's four cases and is meant to show equilibrium glide, the phugoid, and why a fast throw loops. The desktop window is that lab: airflow loudness follows true airspeed, and a flight is not scored there.

The same model runs in the browser, on a phone or a desktop: [Angry Paper Bird](https://sahandrb.github.io/paper-airplane-m1/). The page is [`docs/index.html`](docs/index.html). GitHub Pages should serve the `docs/` folder on `main`.

![Presets A–D launched together: the slower throws glide, D loops](docs/images/hook_four_throws.gif)

*Presets A–D launched together from 2 m. The slower throws glide down, D loops, and the clip ends on the question: throw harder, fly farther?*

![Flight lab window](docs/images/flight_lab.png)



## Features

- The professor's four-state point-mass model, with constant lift and drag coefficients.
- Pre-launch sliders for launch speed and flight-path angle, with presets A–D.
- Reference integration to 6 s (altitude may go below the ground) and Physical flight that stops at the ground.
- Playback of a precomputed trajectory, persistent trails, and RESET / RESTART overlay.
- A linearized phugoid overlay, a Monte Carlo throw scatter, and a landing-range heatmap.
- Matplotlib figures that follow the professor's two plots, plus a headless command-line export.
- Angry Paper Bird, a phone-and-desktop web lab: CG, elevator, wing area, aspect ratio, Oswald efficiency, launch speed, flight-path angle, and a headwind/gust switch, with four presets and a score out of 100.

## Physics in one paragraph

The state is true airspeed \(V\), flight-path angle \(\gamma\), altitude \(h\), and range \(r\). Dynamic pressure is \(\tfrac{1}{2}\rho V^2\). Lift and drag use the constant coefficients at \((L/D)_{\max}\). The path equations are the professor's: drag and the gravity component change \(V\), lift and the gravity component change \(\gamma\), and \(\dot h = V\sin\gamma\), \(\dot r = V\cos\gamma\). The dart is drawn at the instantaneous pitch \(\theta = \alpha_* + \gamma\). Angle of attack stays at \(\alpha_*\). There is no pitch inertia, wind, or stall. Homework constants are \(S = 0.017\,\mathrm{m}^2\), \(AR = 0.86\), Oswald efficiency \(e = 0.9\), \(m = 0.003\,\mathrm{kg}\), \(g = 9.8\,\mathrm{m/s}^2\), \(\rho = 1.225\,\mathrm{kg/m}^3\), \(C_{D0} = 0.02\), and an initial height of \(2\,\mathrm{m}\).

### Best glide

![Preset A, best glide, Physical mode](docs/images/best_glide_preset_a.gif)

*Preset A in Physical mode: launched at \(V^* = 3.55\,\mathrm{m/s}\) and \(\gamma^* = -10.28^\circ\), the dart holds the best-glide path and lands at \(11.0\,\mathrm{m}\) from a height of \(2\,\mathrm{m}\) (\(L/D = 5.51\)).*

### Phugoid

![Preset B, level throw at V*, Phugoid mode](docs/images/phugoid_preset_b.gif)

*Preset B, thrown level at \(V_0 = V^* = 3.55\,\mathrm{m/s}\): speed and height oscillate out of step as the dart trades kinetic and potential energy. The speed peaks are about \(1.64\,\mathrm{s}\) apart; the linearized phugoid has period \(T = 1.64\,\mathrm{s}\) and damping ratio \(\zeta = 0.19\).*

### Why a fast throw loops

![Preset D, loop in Reference mode](docs/images/loop_preset_d.gif)

*Preset D, \(V_0 = 3V^* = 10.65\,\mathrm{m/s}\) and level: at launch the lift is \(L/W = 8.86\) times the weight, so the path turns up and goes all the way around one full loop. The path angle reaches \(\gamma_{\max} = 388.7^\circ\) and the peak height is \(4.42\,\mathrm{m}\).*

## Angry Paper Bird

[Angry Paper Bird](https://sahandrb.github.io/paper-airplane-m1/). No install. It is the page in `docs/`.

Aim with the sliders, then sling. The fork pulls back and snaps; the path that follows is still the point-mass flight.

Before launch, the dashed path is the point-mass trajectory for the sliders. Launch flies it. Replay repeats that flight. Reset returns to the Balanced preset and leaves the best score stored in the browser.

| Control | What it changes |
| --- | --- |
| Center of gravity | Static margin about the quarter-chord aerodynamic center. Design is 15% chord. |
| Elevator | Trailing-edge-up trim, measured from the fold that holds \((L/D)_{\max}\). |
| Wing area, aspect ratio, Oswald efficiency | The homework lift slope and parabolic polar. |
| Launch speed and flight-path angle | The throw. Empty of an edit, Balanced and Long Glide use that wing's \(V^*\) and \(\gamma^*\). |
| Headwind + gust | A steady headwind in the range rate, plus one vertical 1-cosine gust. |

Presets: **Balanced** (the homework equilibrium glide), **Long Glide** (higher aspect ratio, still on its equilibrium), **Nose-Heavy Dive**, and **Tail-Heavy Stall**.

On landing the page scores the flight out of 100: range (35), duration (20), stability (25, a phugoid residual or time past stall), and landing (20, sink rate against the best-glide sink). One sentence says what the trim did. The best total is kept in `localStorage`.

Balanced is the Python physical case a: about \(11.03\,\mathrm{m}\) in \(3.16\,\mathrm{s}\). With the design CG, no extra elevator, and the wind off, the web integrator matches that landing. CG, elevator, the stall break, and the wind are the extensions in [docs/theory.md](docs/theory.md). They are off for the homework cases.

The same four scores from Python, without opening the window:

```bash
python -m paper_airplane --score
```

## Install

Python 3.10 or newer.

```bash
python3 -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows (cmd):
.venv\Scripts\activate
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
python -m paper_airplane
```

## Run

```bash
python -m paper_airplane
```

`python main.py` does the same thing.

Headless figures, without opening the window:

```bash
python -m paper_airplane --reference-plots
python -m paper_airplane --heatmap
```

Generated plots and CSV files go under `outputs/` (gitignored).

## Controls

![Flight lab demo: presets 1–4, Tab for mode, Space to launch, P for plots](docs/images/flight_lab_demo.gif)

*Using the lab: keys 1–4 pick presets A–D, Tab changes the mode, Space launches, and P shows the plots.*

Before launch, sliders and the mouse set \(V_0\) and \(\gamma_0\). Tab cycles Reference, Physical, Phugoid, Monte Carlo, and Heatmap.

| Key | Action |
| --- | --- |
| 1 / 2 / 3 / 4 | Presets A, B, C, D |
| Tab | Cycle mode |
| Space or Enter | Launch. During flight, Space pauses and resumes; the picture and the sound both freeze |
| F9 | Record or stop. The mp4 is only this window, with flight sound and the microphone |
| R | RESET (clear trails and legend, return to the launcher) |
| T | RESTART (return to the launcher, keep trails) |
| H | Drop A–D Reference trails |
| P | Show plots of the last run, or of A–D |
| E | Export the last run |
| A | About panel (close with A or Esc) |
| Esc | Close About, or quit prompt; during flight, abort and keep the partial trail |
| - / = or [ / ] | Playback speed 0.25× / 1× / 4× |

PAUSE and REC are on the ground bar. A recording is written to `outputs/capture_YYYYMMDD_HHMMSS.mp4`. Pause freezes the picture and the flight sound, and the recording keeps going so a microphone explanation is included.

RESET clears trails. RESTART flies again and keeps them.

After a run, Space launches again from the current sliders and keeps existing trails.

## Outputs

Show plots opens the Matplotlib figures. Export writes PNG and CSV files into `outputs/run_YYYYMMDD_HHMMSS/`. The model notes are in [docs/theory.md](docs/theory.md) and the checks are in [docs/validation.md](docs/validation.md).

## Assumptions and limitations

- Point mass. Angle of attack is fixed. Pitch inertia is not in the model.
- \(C_L\) is constant. There is no stall model.
- No wind, gusts, or ground effect.
- Assumption: illustrative hand-throw scatter. In Monte Carlo mode the default speed jitter is \(0.20\,\mathrm{m/s}\) and the default angle jitter is \(3.0^\circ\). These sigmas are not from Stengel and not from a measured data set.
- Reference mode integrates to \(t = 6\,\mathrm{s}\) with no ground event, so altitude may be negative. Physical mode stops at \(h = 0\).
- The web lab's stall angle (16°), pitch inertia, and gust are illustrations for a paper wing. They are not in Stengel's example. At the design CG, with no extra elevator and the wind off, the path is the homework point mass.

## References

MA Amiri Atashgah,
Dynamic Systems Modeling and Simulation,YouTube Course: https://youtube.com/playlist?list=PLC_15c6Jqkffk3kzR83NeFxckuQ8BlfPU&si=TSSnv2SU9efLekK_



- Stengel, R. F. (2005). *Flight Dynamics*. Princeton University Press. Example 1.3-1, Paper Airplane Flight Path.
- Paper Airplane Simulation: https://stengel.mycpanel.princeton.edu/PaperPlane.html
- PaperPlane.m (the professor's code): https://stengel.mycpanel.princeton.edu/PaperPlane.m
- MAE 331 Lecture 1: https://stengel.mycpanel.princeton.edu/MAE331Lecture1.pdf
- MAE 331 Lecture 3 (Helmbold): https://stengel.mycpanel.princeton.edu/MAE331Lecture3.pdf
- MAE 331 Lecture 11 (path equations): https://stengel.mycpanel.princeton.edu/MAE331Lecture11.pdf
- Book page: https://stengel.mycpanel.princeton.edu/FlightDynamics.html
- Lanchester, F. W. (1908). *Aerodonetics*. https://archive.org/details/aerodoneticscon02lancgoog
- MIT OCW 16.333: https://ocw.mit.edu/courses/16-333-aircraft-stability-and-control-fall-2004/
- MIT Unified Engineering phugoid notes: https://ocw.mit.edu/courses/16-01-unified-engineering-i-ii-iii-iv-fall-2005-spring-2006/4e932d24f9d4b17918820220ce1bd11e_phugoid.pdf
- SciPy RK23: https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.RK23.html
- Li, Goodwill, Wang, Ristroph, *J. Fluid Mech.* (2022): https://www.cambridge.org/core/journals/journal-of-fluid-mechanics/article/centre-of-mass-location-flight-modes-stability-and-dynamic-modelling-of-gliders/D4983A693B836A364D19C95B4D5FFC3B
- Ng, Kng, Pey, Skvortsov, AIAA 2009-3958, On the Aerodynamics of Paper Airplanes: https://lactea.ufpr.br/wp-content/uploads/2018/08/On_the_Aerodynamics_of_Paper_Airplanes.pdf
- NASA Glenn, three forces on a glider: https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/three-forces-on-a-glider/

## Asset attribution

The dart, dusk field, catapult, and scene preview images were made for this project; they are illustrations, not photographs. The airflow and launch sounds are synthesized with numpy. See [assets/ATTRIBUTION.md](assets/ATTRIBUTION.md).

## About the Project

Sahand Ranjbaripour designed and built this simulator: the software architecture, the numerical simulation (adaptive RK integration, best-glide trim, linearized phugoid analysis, Monte Carlo and launch-condition heatmap), the interactive visualization and audio, the automated test suite, and the documentation.

The starting point is the paper-airplane example (Stengel, Example 1.3-1) taught in the **Advanced Flight Dynamics** course at the **University of Tehran** by **Dr. M. A. Amiri Atashgah** ([@atashgah](https://github.com/atashgah)). The point-mass equations of motion and the homework constants follow the course.

## Author

**Sahand Ranjbaripour** ([@sahandrb](https://github.com/sahandrb)), creator and developer. MSc student in Aerospace Engineering, University of Tehran.

## Acknowledgments

Thanks to Dr. M. A. Amiri Atashgah for the Advanced Flight Dynamics course and the problem that started this project. The flight model follows Robert F. Stengel, *Flight Dynamics* (Princeton University Press, 2005), Example 1.3-1.
