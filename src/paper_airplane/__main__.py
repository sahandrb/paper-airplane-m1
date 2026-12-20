"""Command line entry: python -m paper_airplane."""

from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Paper Airplane Flight Lab.")
    parser.add_argument(
        "--reference-plots",
        action="store_true",
        help="Write Figure 1 and Figure 2 for cases a-d.",
    )
    parser.add_argument(
        "--heatmap",
        action="store_true",
        help="Write the physical landing-range heatmap.",
    )
    parser.add_argument(
        "--score",
        action="store_true",
        help="Print scores for the four web-lab presets and exit.",
    )
    args = parser.parse_args(argv)
    if args.score:
        from paper_airplane.flightlab import format_score_report

        print(format_score_report())
    if args.reference_plots or args.heatmap:
        import matplotlib

        matplotlib.use("Agg", force=True)
        from paper_airplane.plots import write_heatmap, write_reference_plots

        if args.reference_plots:
            print(write_reference_plots())
        if args.heatmap:
            print(write_heatmap())
        return 0
    if args.score:
        return 0
    from paper_airplane.app.main import run_app

    return run_app()


if __name__ == "__main__":
    raise SystemExit(main())
