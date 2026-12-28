"""Text summary, CSV tables and saving of figures."""
import csv
import json
from pathlib import Path

import numpy as np

from .. import config
from ..calculation import design, simulate, thermal
from . import plots


def analyse(cfg):
    """Everything except the parametric study: design, fixed field, year, figures, text."""
    result = design.optimise(cfg, full=True)
    b = result["best"]
    out = dict(result=result, best=b, figures={}, field=None, year=None)
    if b:
        out["figures"] = {"system": plots.system(cfg), "layout": plots.layout(cfg, b), "design": plots.design_point(cfg, b),
                          "alternatives": plots.alternatives(cfg, result), "tilt_spacing": plots.tilt_spacing(cfg, b)}
    try:
        add_field(cfg, out, result)
    except config.InputError as e:
        result["warnings"].append(str(e))
    out["text"] = summary(cfg, out)
    return out


def evaluate(cfg):
    """Only the fixed field described in [fixed_field]."""
    out = dict(result=None, best=None, figures={})
    config.check(cfg)
    add_field(cfg, out, None)
    out["text"] = field_text(cfg, out)
    return out


def add_field(cfg, out, result):
    out["field"] = f = simulate.fixed_field(cfg, result)
    out["year"] = y = simulate.year(cfg, f)
    out["figures"]["daily_profiles"] = plots.daily(cfg, f)
    out["figures"]["year"] = plots.yearly(cfg, f, y)


def summary(cfg, o):
    r, b = o["result"], o["best"]
    lines = [f"SOLAR FIELD DESIGN - {plots.case_text(cfg)}".replace("°", " "), "=" * 78]
    if b:
        c, loop = cfg["collector"], thermal.loop(cfg)
        lines += [
            f"Collector               {c['name']}  (eta0 {c['eta0']:g}, a1 {c['a1']:g}, a2 {c['a2']:g})",
            f"Arrangement             {b['collectors']:.0f} collectors = {b['parallel']:.0f} parallel strings x "
            f"{b['series']:.0f} in series",
            f"                        {b['rows']:.0f} rows of {b['per_row']:.0f} strings, collector area {b['area_m2']:.0f} m2",
            f"Tilt, azimuth, spacing  {b['tilt']:.0f} deg / {plots.facing(b['azimuth']).replace('°', ' deg')} / {b['pitch']:.2f} m",
            f"Land                    {b['site_width']:.1f} x {b['site_depth']:.1f} m, {b['land_m2']:.0f} m2",
            f"Design conditions       {b['G']:.0f} W/m2 on the tilted plane, ambient {b['Ta']:.1f} C",
            f"Flow                    {b['flow']:.2f} kg/s total, {b['flow_Lh']:.0f} L/h per string",
            f"Heat delivered          {b['heat_W'] / 1000:.0f} kW (load {cfg['process']['heat_load_kW']:g} kW), "
            f"pipe loss {b['pipe_loss_W'] / 1000:.1f} kW",
            f"Efficiency              collectors {100 * b['eta_collector']:.1f} %, field {100 * b['eta_field']:.1f} %",
            f"Collector loop          {loop[0]:g} to {loop[1]:g} C (heat exchanger difference "
            f"{cfg['process']['exchanger_approach_K']:g} K)",
            f"Pressure drop / pump    {b['dp'] / 1000:.0f} kPa / {b['pump_W']:.0f} W, mains DN {b['DN_main']:.0f}",
            f"Pump selected           {b['pumps']:.0f} x {cfg['pump']['name']}",
            f"Overheating protection  cooler {b['cooler_W'] / 1000:.0f} kW, expansion vessel, safety valves "
            f"(no flow: {c['stagnation_temperature_C']:g} C, limit {c['max_temperature_C']:g} C)",
            f"Investment              {b['capex'] / 1e6:.2f} million EGP (most prices are assumptions - see inputs.ini)", "",
            "Temperature after each collector (C): " + "  ".join(f"{t:.1f}" for t in design.profile(cfg, b)[0]), "",
            f"DESIGN ALTERNATIVES ({len(r['all']['tilt']):,} fields calculated, {int(r['all']['feasible'].sum()):,} feasible; "
            "selected: lowest cost per year)",
            f"{'':<24}{'ser x par':>10}{'collectors':>11}{'tilt':>6}{'azim':>6}{'space m':>9}{'land m2':>9}"
            f"{'pump W':>8}{'M EGP':>8}{'kEGP/year':>11}"]
        for a in r["table"]:
            if a["feasible"]:
                sp = f"{a['series']:.0f} x {a['parallel']:.0f}"
                lines.append(f"{a['label']:<24}{sp:>10}{a['collectors']:>11.0f}{a['tilt']:>6.0f}{a['azimuth'] + 0:>6.0f}"
                             f"{a['pitch']:>9.2f}{a['land_m2']:>9.0f}{a['pump_W']:>8.0f}{a['capex'] / 1e6:>8.2f}{a['cost_year'] / 1000:>11,.0f}")
            else:
                lines.append(f"{a['label']}  -> NOT FEASIBLE")
    lines += ["", "WARNINGS"] + [f"  ! {w}" for w in r["warnings"]] if r["warnings"] else []
    if o["field"]:
        lines += ["", field_text(cfg, o)]
    return "\n".join(lines)


def field_text(cfg, o):
    f, y, p = o["field"], o["year"], cfg["process"]
    t = y["total"]
    lines = ["PERFORMANCE OF THE FIXED FIELD", "-" * 78,
             f"{f['collectors']:.0f} collectors ({f['series']:.0f} in series x {f['parallel']:.0f}), tilt {f['tilt']:.0f}, "
             f"azimuth {f['azimuth'] + 0:.0f}, row spacing {f['pitch']:.2f} m, {cfg['fixed_field']['control']} flow, "
             f"load {p['heat_load_kW']:g} kW from {p['operating_start_h']:g} to {p['operating_end_h']:g} h",
             f"{'month':<7}{'demand':>9}{'solar used':>12}{'unmet':>9}{'surplus':>9}   MWh    hours/day below target temperature"]
    for m in y["months"]:
        lines.append(f"{config.MONTHS[m['month'] - 1]:<7}{m['demand'] / 1000:>9.1f}{m['used'] / 1000:>12.1f}"
                     f"{m['unmet'] / 1000:>9.1f}{m['surplus'] / 1000:>9.1f}{m['hours_cold']:>13d}")
    lines.append(f"{'YEAR':<7}{t['demand'] / 1000:>9.1f}{t['used'] / 1000:>12.1f}{t['unmet'] / 1000:>9.1f}{t['surplus'] / 1000:>9.1f}")
    lines.append(f"Solar fraction {100 * t['solar_fraction']:.1f} % (at full outlet temperature: "
                 f"{100 * t['used_hot'] / t['demand']:.1f} %), pump energy {t['pump']:.0f} kWh/year")
    if o.get("best") and f["collectors"] == o["best"]["collectors"]:
        lines.append(f"Cost of solar heat {simulate.heat_cost(cfg, o['best']['capex'], t):.2f} EGP/kWh (most prices assumed)")
    lines += [f"  ! {w}" for w in y["warnings"]]
    return "\n".join(lines)


def figure_file(folder, name):
    """Place of a figure: figures/, and figures/parametric_study/ for the studies."""
    study = name.startswith(("param_", "sensitivity_"))
    path = Path(folder) / "figures" / ("parametric_study" if study else "") / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def save(folder, cfg, out=None, study=None):
    """Write summary.txt, tables/ and figures/ into the folder."""
    folder = Path(folder)
    (folder / "tables").mkdir(parents=True, exist_ok=True)

    def table(name, rows):
        keys = list(dict.fromkeys(k for r in rows for k in r))
        with open(folder / "tables" / name, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, keys)
            w.writeheader()
            w.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in r.items()} for r in rows)

    if out:
        (folder / "summary.txt").write_text(out["text"], encoding="utf-8")
        if out["best"]:
            table("alternatives.csv", out["result"]["table"])
            (folder / "tables" / "design.json").write_text(json.dumps(out["best"], indent=1), encoding="utf-8")
        if out["field"]:
            table("fixed_field_year.csv", out["year"]["months"])
            hours = []
            for key in ("summer_month", "winter_month"):
                m = int(cfg["fixed_field"][key])
                d = simulate.day(cfg, out["field"], m)
                hours += [dict(month=config.MONTHS[m - 1], **{k: float(np.broadcast_to(v, 24)[h]) for k, v in d.items()})
                          for h in range(24)]
            table("fixed_field_days.csv", hours)
        for name, fig in out["figures"].items():
            fig.savefig(figure_file(folder, name), dpi=170, bbox_inches="tight")
    if study:
        for name, fig in study[0].items():
            fig.savefig(figure_file(folder, name), dpi=170, bbox_inches="tight")
        table("parametric_study.csv", study[1])
