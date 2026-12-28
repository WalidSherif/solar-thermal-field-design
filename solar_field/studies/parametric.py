"""Automatic parametric study: a complete redesign for every value listed in inputs.ini."""
from .. import config
from ..calculation import design
from ..reporting import plots

TITLES = {
    "site.city": "city", "process.feed_inlet_C": "feed inlet temperature (°C)",
    "site.ambient_temperature_C": "ambient temperature (°C)", "process.heat_load_kW": "heat load (kW)",
    "process.outlet_C": "outlet temperature (°C)", "site.irradiance_factor": "irradiance factor",
    "process.exchanger_approach_K": "exchanger difference (K)",
    "collector.eta0": "optical efficiency η₀", "collector.a1": "heat loss coefficient a₁ (W/m²K)",
    "collector.a2": "heat loss coefficient a₂ (W/m²K²)", "orientation.tilt": "tilt (°)",
    "orientation.azimuth": "azimuth (°, west +)", "orientation.shading_start_h": "start of shade-free window (h)",
    "cost.collector_price": "collector price (EGP)", "site.soiling_factor": "dust factor (1 = clean)",
    "optimizer.max_series": "longest string allowed (collectors)"}
title = lambda name: TITLES.get(name, name)
KEEP = ("series", "parallel", "per_row", "rows", "collectors", "tilt", "azimuth", "pitch", "land_m2", "pump_W", "dp",
        "capex", "eta_field", "G", "Ta", "flow", "heat_W")


def redesign(cfg, changes, month=None):
    """Best design after changing some inputs, reduced to the numbers that are plotted."""
    b = design.optimise(config.with_changes(cfg, changes), month, compare=False)["best"]
    return dict(feasible=False) if b is None else {"feasible": True, **{k: b[k] for k in KEEP}}


def vary(cfg, name, values):
    return [{"value": v, **redesign(cfg, {name: v})} for v in values]


def as_list(v):
    return v if isinstance(v, list) else [v]


def run(cfg, progress=lambda done, total, text: None):
    """Returns figures {file name: Figure} and rows for the results table."""
    studies = {k: as_list(v) for k, v in cfg["parametric"].items()}
    c = cfg["combined"]
    names, xs, ys = as_list(c["tornado_inputs"]), as_list(c["x_values"]), as_list(c["y_values"])
    names = [n for n in names if isinstance(config.with_changes(cfg, {})[n.split(".")[0]][n.split(".")[1]], float)]
    cities = studies.get("site.city", [cfg["site"]["city"]])
    total = len(studies) + len(cities) + 2
    figs, rows, done = {}, [], 0

    def tick(text):
        nonlocal done
        done += 1
        progress(done, total, text)

    for name, values in studies.items():
        recs = vary(cfg, name, values)
        rows += [dict(study=name, **r) for r in recs]
        figs["param_" + name.split(".")[1]] = plots.parameter(cfg, name, title(name), recs)
        tick(title(name))
    data = {}
    for city in cities:
        data[city] = [redesign(cfg, {"site.city": city}, m) for m in range(1, 13)]
        rows += [dict(study="city and month", value=f"{city} {config.MONTHS[i]}", **r) for i, r in enumerate(data[city])]
        tick(f"{city}, 12 months")
    figs["param_city_month"] = plots.city_month(cfg, data)

    d, base, bars = c["tornado_change"], redesign(cfg, {}), []
    if base["feasible"]:
        for n in names:
            v = cfg[n.split(".")[0]][n.split(".")[1]]
            low, high = redesign(cfg, {n: v * (1 - d)}), redesign(cfg, {n: v * (1 + d)})
            bars.append((title(n), low, high, base))
            rows += [dict(study=f"tornado {n}", value=v * f, **r) for f, r in ((1 - d, low), (1 + d, high))]
        figs["sensitivity_tornado"] = plots.tornado(cfg, d, bars)
    tick("tornado")
    recs = [[redesign(cfg, {c["x"]: x, c["y"]: y}) if not (c["x"], c["y"]) == ("process.feed_inlet_C", "process.outlet_C")
             or y > x else dict(feasible=False) for x in xs] for y in ys]
    rows += [dict(study="combined", value=f"{c['x']}={x:g} {c['y']}={y:g}", **r)
             for y, line in zip(ys, recs) for x, r in zip(xs, line)]
    if any(r["feasible"] for line in recs for r in line):
        figs["sensitivity_combined"] = plots.combined(cfg, title(c["x"]), xs, title(c["y"]), ys, recs)
    tick("combined study")
    return figs, rows
