"""Solar thermal field design tool.

    python main.py                 open the dashboard with the 3D field (easiest)
    python main.py design          size the field from inputs.ini
    python main.py evaluate        performance of the existing field in [fixed_field]
    python main.py parametric      all parametric and sensitivity plots
    python main.py validate        compare the program with hand calculations
    python main.py all             design, parametric and validate together

Change inputs without editing a file:
    python main.py design --set site.city=Aswan process.heat_load_kW=500
"""
import argparse
import sys
from pathlib import Path


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("command", nargs="?", default="dashboard",
                   choices=["dashboard", "design", "evaluate", "parametric", "validate", "all"])
    a.add_argument("--inputs", default=None, help="another input file")
    a.add_argument("--out", default=str(Path(__file__).parent / "outputs"), help="results folder")
    a.add_argument("--set", nargs="+", default=[], metavar="section.key=value", help="change inputs for this run")
    args = a.parse_args()
    try:
        import matplotlib, numpy                                            # noqa: F401
    except ImportError:
        sys.exit("Please install the two required packages first:  python -m pip install numpy matplotlib")
    if args.command == "dashboard":
        from dashboard import server
        return server.start(args.inputs)

    from solar_field import config
    from solar_field.reporting import summary
    from solar_field.studies import parametric, validate
    try:
        cfg = config.load(args.inputs)
        for item in args.set:
            if "=" not in item:
                raise config.InputError(f"--set needs section.key=value, not '{item}'")
        cfg = config.with_changes(cfg, dict(i.split("=", 1) for i in args.set))
        if args.command in ("design", "all"):
            out = summary.analyse(cfg)
            print(out["text"])
            summary.save(args.out, cfg, out)
        if args.command == "evaluate":
            out = summary.evaluate(cfg)
            print(out["text"])
            summary.save(args.out, cfg, out)
        if args.command in ("parametric", "all"):
            config.check(cfg)
            study = parametric.run(cfg, lambda i, n, t: print(f"  parametric study {i}/{n}: {t}"))
            summary.save(args.out, cfg, study=study)
        failed = False
        if args.command in ("validate", "all"):
            rows = validate.run(cfg)
            t = validate.text(rows)
            print(t)
            Path(args.out).mkdir(parents=True, exist_ok=True)
            (Path(args.out) / "validation.txt").write_text(t, encoding="utf-8")
            failed = any(not r[-1] for r in rows)
        print(f"\nResults saved in {args.out}")
        sys.exit(1 if failed else 0)
    except config.InputError as e:
        sys.exit(f"INPUT ERROR: {e}")


if __name__ == "__main__":
    main()
