"""Performance of an existing (fixed) field through the day and the year."""
import numpy as np

from .. import config
from . import design, solar
from .hydraulics import network, pump_warning
from .thermal import before_pipe, flow_for_outlet, fluid, loop, string_outlet


def fixed_field(cfg, result=None):
    """The field described in [fixed_field]; every 'auto' is filled from the automatic design."""
    f, p = cfg["fixed_field"], cfg["process"]
    names = {"series": "series", "parallel_strings": "parallel", "strings_per_row": "per_row",
             "tilt": "tilt", "azimuth": "azimuth", "row_pitch_m": "pitch"}
    best = None
    if any(f[k] == "auto" for k in names):
        best = (result or design.optimise(cfg))["best"]
        if best is None:
            raise config.InputError("No feasible automatic design to evaluate - fill in all of [fixed_field]")
    v = {new: float(best[new] if f[old] == "auto" else f[old]) for old, new in names.items()}
    v["per_row"] = min(v["per_row"], v["parallel"])
    v["rows"] = float(np.ceil(v["parallel"] / v["per_row"]))
    row_depth = cfg["collector"]["length_m"] * float(solar.cos(v["tilt"]))
    if v["rows"] > 1 and v["pitch"] < row_depth - 1e-6:
        raise config.InputError(f"The row spacing of {v['pitch']:g} m is shorter than one row seen from above ({row_depth:.2f} m): "
                                "the rows would overlap")
    _, cp, _ = fluid(cfg, sum(loop(cfg)) / 2)
    if f["flow_kgs"] != "auto":
        v["flow"] = float(f["flow_kgs"])
    elif best and v["series"] * v["parallel"] == best["collectors"]:
        v["flow"] = best["flow"]
    else:
        v["flow"] = p["heat_load_kW"] * 1000 / cp / (p["outlet_C"] - p["feed_inlet_C"])
    v["collectors"] = v["series"] * v["parallel"]
    v["area_m2"] = v["collectors"] * cfg["collector"]["area_m2"]
    v.update({k: float(x) for k, x in design.geometry(
        cfg, v["series"], v["per_row"], v["rows"], v["tilt"], v["azimuth"], v["pitch"]).items()})
    return v


def day(cfg, field, month):
    """24 hourly results for the mean day of a month."""
    p, c, f = cfg["process"], cfg["collector"], field
    sky = solar.hourly_sky(cfg, month)
    r = solar.tilted(cfg, sky, f["tilt"], f["azimuth"], f["pitch"])
    rows = f["parallel"] / f["per_row"]                       # not a whole number when the last row is incomplete
    S = r["S"] - (rows - 1) / rows * (r["S"] - r["S_shaded"])
    Ta, (Tin, Tset) = sky["t_amb"], loop(cfg)                 # water of the collector loop, not of the process
    rho, cp, _ = fluid(cfg, (Tin + Tset) / 2)
    demand = np.where(design.window(p["operating_start_h"], p["operating_end_h"]), p["heat_load_kW"], 0.0)

    m = np.full(24, f["flow"] / f["parallel"])
    net = network(cfg, m, f["series"], f["per_row"], rows, f["pitch"], f["string_width"], Tin, Tset)

    def plant_outlet(m, net):
        flow = m * f["parallel"] * cp
        Ti = Tin - net["UA_cold"] * (Tin - Ta) / flow
        To = string_outlet(cfg, Ti, S, Ta, m * cp, f["series"])
        return To, To - net["UA_hot"] * (To - Ta) / flow

    if cfg["fixed_field"]["control"] == "variable":         # pump speed holds the outlet temperature
        low, high = c["flow_min_Lh"] / 3.6e6 * rho, min(c["flow_max_Lh"] / 3.6e6 * rho, cfg["pump"]["max_speed_ratio"] * m[0])
        low = min(low, high)
        for _ in range(4):                                  # pipe temperature drops depend on the flow
            flow = m * f["parallel"] * cp
            Ti = Tin - net["UA_cold"] * (Tin - Ta) / flow
            m, _, _ = flow_for_outlet(cfg, Ti, before_pipe(Tset, Ta, net["UA_hot"], flow), S, Ta,
                                      np.full(24, f["series"]), low, high, cp)
        speed = network(cfg, m, f["series"], f["per_row"], rows, f["pitch"], f["string_width"], Tin, Tset,
                        net["sizes"], f["flow"] / f["parallel"])   # the installed pipes stay the same
        net = {**net, "pump_W": speed["pump_W"], "dp": speed["dp"]}
    To_field, To = plant_outlet(m, net)
    heat = m * f["parallel"] * cp * (To - Tin) / 1000
    on = (demand > 0) & (heat > 0)                          # controller stops the pump when nothing is gained
    heat = np.where(on, heat, 0)
    G = r["G"]
    with np.errstate(divide="ignore", invalid="ignore"):
        eta = np.where(on & (G > 0), heat * 1000 / (G * f["area_m2"]), np.nan)
    used = np.minimum(heat, demand)                         # the cooler removes the rest; t_out is the outlet with the cooler off
    return dict(hour=sky["hour"], G=G, t_amb=Ta, heat=heat, demand=demand, used=used,
                unmet=demand - used, surplus=heat - used, t_out=np.where(on, To - p["exchanger_approach_K"], np.nan),
                t_collector=np.where(on, To_field, np.nan), eta=eta, flow=np.where(on, m * f["parallel"], 0),
                pump_kW=np.where(on, net["pump_W"], 0) / 1000, shade=r["shade"], dp=net["dp"], on=on)


def flow_warnings(cfg, f):
    """A typed field can have a flow outside the limits of the collector, or need a larger pump: say so."""
    c, (cold, hot), m = cfg["collector"], loop(cfg), f["flow"] / f["parallel"]
    rho = fluid(cfg, (cold + hot) / 2)[0]
    Lh, warn = m / rho * 3.6e6, []
    if not 0.999 * c["flow_min_Lh"] <= Lh <= 1.001 * c["flow_max_Lh"]:
        warn.append(f"The design flow of {Lh:.0f} L/h per string is outside the limits of the collector "
                    f"({c['flow_min_Lh']:g} to {c['flow_max_Lh']:g} L/h)")
    net = network(cfg, m, f["series"], f["per_row"], f["parallel"] / f["per_row"], f["pitch"], f["string_width"], cold, hot)
    return warn + pump_warning(cfg, f["flow"] / rho, net["dp"], rho)


def year(cfg, field):
    """Monthly and annual energy totals [kWh], solar fraction and warnings."""
    p, rows, warn = cfg["process"], [], []
    for m in range(1, 13):
        d, n = day(cfg, field, m), solar.MONTH_DAYS[m - 1]
        rows.append(dict(month=m, irradiation=d["G"].sum() * field["area_m2"] / 1000 * n,
                         demand=d["demand"].sum() * n, used=d["used"].sum() * n, unmet=d["unmet"].sum() * n,
                         surplus=d["surplus"].sum() * n, pump=d["pump_kW"].sum() * n,
                         used_hot=d["used"][np.nan_to_num(d["t_out"]) >= p["outlet_C"] - 0.5].sum() * n,
                         surplus_peak=d["surplus"].max(),
                         hours_cold=int(np.sum(d["on"] & (d["t_out"] < p["outlet_C"] - 0.05))),
                         t_max=np.nanmax(d["t_collector"]) if d["on"].any() else np.nan))
    total = {k: sum(r[k] for r in rows) for k in ("irradiation", "demand", "used", "used_hot", "unmet", "surplus", "pump")}
    total["surplus_peak"] = max(r["surplus_peak"] for r in rows)
    total["solar_fraction"] = total["used"] / total["demand"]
    total["t_max"] = np.nanmax([r["t_max"] for r in rows])
    if field["rows"] > 1:
        warn += design.shading_warning(cfg, field["tilt"], field["azimuth"], field["pitch"])
    warn += flow_warnings(cfg, field)
    if total["t_max"] > 95 and cfg["fluid"]["type"] == "water":
        warn.append(f"The collector water reaches {total['t_max']:.0f} C, and a few kelvin more while the cooler operates. The loop must stay pressurized")
    if total["unmet"] > 0.005 * total["demand"]:
        warn.append(f"Unmet demand {total['unmet'] / 1000:.0f} MWh/year "
                    f"({100 - 100 * total['solar_fraction']:.0f} % of the demand). A backup heater is required")
    return dict(months=rows, total=total, warnings=warn)


def heat_cost(cfg, capex, total):
    """Levelised cost of the used solar heat [EGP/kWh]."""
    return design.cost_per_year(cfg, capex, total["pump"]) / max(total["used"], 1)
