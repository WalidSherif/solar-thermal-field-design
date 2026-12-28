"""Automatic sizing: deterministic optimization of tilt, azimuth, series length and row length.

One objective (lowest cost per year) with hard limits. No weights and no random numbers: every combination
of a fixed list is calculated, so the same inputs always give the same field.
"""
import numpy as np

from .. import config
from . import solar
from .hydraulics import network, pump_warning, pumps_needed, row_width
from .thermal import before_pipe, flow_for_outlet, fluid, loop, string_profile

OBJECTIVE = "cost_year"                                    # the quantity that is minimised
SINGLE = {"fewest collectors": "collectors", "least land": "land_m2", "least pumping power": "pump_W"}    # only for comparison
TILT_STEP, AZIMUTH_STEP = 1, 5                             # grid of the search [deg]


def window(start, end):
    """Hours whose middle lies inside the window."""
    h = np.arange(24) + 0.5
    return (h > start) & (h < end)


def condition(cfg, tilt, azimuth, month=None):
    """Mean irradiance and ambient temperature over the sizing window for each orientation."""
    p = cfg["process"]
    pitch = cfg["orientation"]["row_pitch_m"]
    pitch = solar.required_pitch(cfg, tilt, azimuth) if pitch == "auto" else np.full(np.shape(tilt), float(pitch))
    sky = solar.hourly_sky(cfg, month or cfg["site"]["month"])
    r = solar.tilted(cfg, sky, tilt, azimuth, pitch)
    w = window(p["sizing_start_h"], p["sizing_end_h"])
    return dict(pitch=pitch, G=r["G"][..., w].mean(-1), S=r["S"][..., w].mean(-1),
                S_shaded=r["S_shaded"][..., w].mean(-1), Ta=sky["t_amb"][w].mean())


def shading_warning(cfg, tilt, azimuth, pitch):
    """A typed row spacing can break the shading criterion: say so (the lost heat is in the calculation)."""
    need, o = float(solar.required_pitch(cfg, tilt, azimuth)), cfg["orientation"]
    if pitch >= need - 0.005:
        return []
    return [f"Row spacing {pitch:.2f} m is smaller than the {need:.2f} m needed at this tilt and azimuth for no shading on day {o['shading_day']:g} of month "
            f"{o['shading_month']:g} from {o['shading_start_h']:g} to {o['shading_end_h']:g} h"]


def costs(cfg, d):
    """Investment [EGP], split by item."""
    c = cfg["cost"]
    items = {
        "Collectors": d["collectors"] * c["collector_price"],
        "Supports": d["collectors"] * cfg["collector"]["gross_m2"] * c["support_per_m2"],
        "Pipes and insulation": d["pipe_price"] * (1 + c["fittings_fraction"]),
        "String valves": d["parallel"] * c["string_valves"],
        "Pump, heat exchanger, controls": d["pumps"] * c["pump_price"] + c["heat_exchanger"] + c["controls"],
        "Overheating protection": d["cooler_W"] / 1000 * c["cooler_per_kW"] + c["expansion_vessel"],
    }
    equipment = sum(items.values())
    items["Installation"] = equipment * c["installation_fraction"]
    items["Contingency"] = equipment * c["contingency_fraction"]
    items["Land"] = d["land_m2"] * c["land_per_m2"]
    return items


def recovery_factor(cfg):
    """Capital recovery factor: the part of an investment that is paid back every year."""
    i, n = cfg["cost"]["discount_rate"], cfg["cost"]["lifetime_years"]
    return i / (1 - (1 + i) ** -n) if i else 1 / n


def cost_per_year(cfg, capex, pump_kWh):
    """Investment spread over the lifetime + maintenance + electricity of the pump [EGP/year]."""
    c = cfg["cost"]
    return capex * (recovery_factor(cfg) + c["maintenance_fraction"]) + pump_kWh * c["electricity_per_kWh"]


def objective_terms(cfg, d):
    """The same cost per year, split by the design targets: collectors, land, pump, and the rest [EGP/year].

    Z = k_N N + k_land A_land + k_pump W_pump + Z_rest. The factors are prices per year, they are not weights.
    """
    c = cfg["cost"]
    per_year = recovery_factor(cfg) + c["maintenance_fraction"]
    extra = 1 + c["installation_fraction"] + c["contingency_fraction"]
    one = (c["collector_price"] + c["support_per_m2"] * cfg["collector"]["gross_m2"]                       # one collector, its support
           + cfg["protection"]["cooler_W_per_m2"] / 1000 * cfg["collector"]["area_m2"] * c["cooler_per_kW"])     # and its share of the cooler
    hours = 365 * (cfg["process"]["operating_end_h"] - cfg["process"]["operating_start_h"])
    k = dict(collector=per_year * extra * one, land=per_year * c["land_per_m2"], pump=c["electricity_per_kWh"] * hours / 1000)
    other = (c["string_valves"] * d["parallel"] + (1 + c["fittings_fraction"]) * d["pipe_price"] + d["pumps"] * c["pump_price"]
             + c["heat_exchanger"] + c["controls"] + c["expansion_vessel"])
    return dict(k=k, one=one, extra=extra, collectors=k["collector"] * d["collectors"], land=k["land"] * d["land_m2"],
                pump=k["pump"] * d["pump_W"], rest=per_year * extra * other)


def geometry(cfg, series, per_row, rows, tilt, azimuth, pitch):
    """Field dimensions [m]. Rows run along x; the field is turned by the azimuth."""
    c, l = cfg["collector"], cfg["land"]
    string_width = series * (c["width_m"] + l["gap_between_collectors_m"]) + l["gap_between_strings_m"]
    width = row_width(cfg, per_row, string_width)
    side = l["header_space_m"] + l["edge_margin_m"]
    depth = (rows - 1) * pitch + c["length_m"] * solar.cos(tilt)
    W, D = width + 2 * side, depth + 2 * l["edge_margin_m"]
    ca, sa = np.abs(solar.cos(azimuth)), np.abs(solar.sin(azimuth))
    return dict(string_width=string_width, width=width, depth=depth, land_m2=W * D,
                site_width=W * ca + D * sa, site_depth=W * sa + D * ca)


def size(cfg, tilt, azimuth, series, per_row, month=None):
    """Size one or many candidate fields (arrays of equal length). Returns a dict of arrays."""
    p, c = cfg["process"], cfg["collector"]
    tilt, azimuth, series, per_row = np.broadcast_arrays(
        *(np.atleast_1d(np.asarray(x, float)) for x in (tilt, azimuth, series, per_row)))
    pairs, back = np.unique(np.stack([tilt, azimuth]), axis=1, return_inverse=True)
    cond = condition(cfg, pairs[0], pairs[1], month)
    back = np.ravel(back)
    pitch, G, S0, S1 = (cond[k][back] for k in ("pitch", "G", "S", "S_shaded"))
    Ta, (Tin, Tout) = cond["Ta"], loop(cfg)
    rho, cp, _ = fluid(cfg, (Tin + Tout) / 2)
    load = p["heat_load_kW"] * 1000
    m_low, m_high = c["flow_min_Lh"] / 3.6e6 * rho, c["flow_max_Lh"] / 3.6e6 * rho

    # The pipe loss depends on the field size and the field size on the pipe loss: repeat a few times.
    rows, m_total = np.ones_like(tilt), np.full_like(tilt, load / cp / (Tout - Tin))
    drop_cold = drop_hot = np.zeros_like(tilt)
    for _ in range(5):
        S = S0 - (rows - 1) / rows * (S0 - S1)              # the front row is never shaded
        m, cold, hot = flow_for_outlet(cfg, Tin - drop_cold, Tout + drop_hot, S, Ta, series, m_low, m_high, cp)
        rows = np.maximum(rows, np.ceil(m_total / (m * per_row) - 1e-9))
        geo = geometry(cfg, series, per_row, rows, tilt, azimuth, pitch)
        net = network(cfg, m, series, per_row, rows, pitch, geo["string_width"], Tin, Tout)
        net.pop("sizes")
        flow = m * per_row * rows
        drop_cold = net["UA_cold"] * (Tin - Ta) / (flow * cp)
        drop_hot = before_pipe(Tout, Ta, net["UA_hot"], flow * cp) - Tout

    d = dict(tilt=tilt, azimuth=azimuth, series=series, per_row=per_row, rows=rows, parallel=per_row * rows,
             collectors=series * per_row * rows, pitch=pitch, G=G, S=S, m_string=m, flow=flow, **geo, **net)
    d["T_field_in"], d["T_field_out"] = Tin - drop_cold, Tout + drop_hot
    d["heat_W"] = flow * cp * (Tout - Tin)                                   # delivered to the process
    d["pipe_loss_W"] = flow * cp * (drop_cold + drop_hot)
    area = d["collectors"] * c["area_m2"]
    d["area_m2"] = area
    d["eta_collector"] = (d["heat_W"] + d["pipe_loss_W"]) / (G * area)
    d["eta_field"] = d["heat_W"] / (G * area)
    d["flow_Lh"] = m / rho * 3.6e6
    d["Ta"] = np.full_like(tilt, Ta)
    d["pumps"] = pumps_needed(cfg, flow / rho, d["dp"], rho)
    d["cooler_W"] = cfg["protection"]["cooler_W_per_m2"] * area
    d["capex"] = sum(costs(cfg, d).values())
    hours = 365 * (p["operating_end_h"] - p["operating_start_h"])            # pump at design power in all operating hours
    d["cost_year"] = cost_per_year(cfg, d["capex"], d["pump_W"] / 1000 * hours)
    land = cfg["land"]
    d["too_cold"], d["too_hot"] = cold, hot
    d["no_space"] = (d["site_width"] > land["available_width_m"] + 1e-6) | \
                    (d["site_depth"] > land["available_depth_m"] + 1e-6)
    d["overlap"] = pitch < c["length_m"] * solar.cos(tilt) - 1e-6               # only possible with a typed row spacing
    d["pressure"] = d["dp"] > c["max_pressure_bar"] * 1e5
    d["too_fast"] = d["v_main"] > cfg["piping"]["max_velocity_ms"] * 1.001       # no standard pipe is large enough
    d["overheated"] = d["T_field_out"] > c["max_temperature_C"]
    d["short"] = d["heat_W"] < load * 0.9999
    d["feasible"] = ~(cold | hot | d["no_space"] | d["overlap"] | d["pressure"] | d["overheated"] | d["too_fast"] | d["short"])
    return d


def take(d, i):
    """Candidate i as a dict of plain numbers."""
    return {k: (bool(v[i]) if v.dtype == bool else float(v[i])) for k, v in d.items()}


def _combos(cfg):
    """Every (collectors in series, strings per row) that can fit on the land."""
    o, c, l = cfg["optimizer"], cfg["collector"], cfg["land"]
    pitch_x = c["width_m"] + l["gap_between_collectors_m"]
    long_side = np.hypot(l["available_width_m"], l["available_depth_m"])
    return [(n, s) for n in range(1, int(o["max_series"]) + 1)
              for s in range(1, 41) if s * (n * pitch_x + l["gap_between_strings_m"]) <= long_side or s == 1]


def _search(cfg, tilts, azimuths, combos, month):
    t, a, k = np.meshgrid(tilts, azimuths, np.arange(len(combos)), indexing="ij")
    ns, sr = np.array(combos, float).T
    return size(cfg, t.ravel(), a.ravel(), ns[k.ravel()], sr[k.ravel()], month)


def minimum(d, key, among=None):
    """Index of the feasible field with the lowest d[key]. Equal values: the cheaper one, then the first one."""
    ok = np.flatnonzero(d["feasible"] if among is None else d["feasible"] & among)
    return int(ok[np.lexsort((d[OBJECTIVE][ok], np.round(d[key][ok], 3)))[0]]) if len(ok) else None


def grid(cfg):
    """All tilts and azimuths of the search. A typed value replaces the list."""
    o = cfg["orientation"]
    lim = o["azimuth_limit"]
    tilts = np.arange(o["tilt_min"], o["tilt_max"] + 0.1, TILT_STEP) if o["tilt"] == "auto" else np.array([o["tilt"]])
    side = np.arange(0, lim + 0.1, AZIMUTH_STEP)
    azimuths = np.unique(np.r_[side, -side]) if o["azimuth"] == "auto" else np.array([o["azimuth"]])
    return tilts, azimuths


def optimise(cfg, month=None, full=False, compare=True):
    """Find the field with the lowest cost per year. Returns dict(best, table, warnings, all).

    full = True   calculates every combination of the grid (used for the selected design, about 1 s)
    full = False  first every third azimuth and fifth tilt, then every step for the best arrangements only. It is several
                  times faster and is used for the many redesigns of the studies. validate.py compares the two.
    compare = False skips the fields that are best in one other quantity (the studies need only the selected field)
    """
    warnings = config.check(cfg)
    tilts, azimuths = grid(cfg)
    combos = _combos(cfg)
    keys = (OBJECTIVE, *SINGLE.values()) if compare else (OBJECTIVE,)
    if full:
        parts = [_search(cfg, [t], azimuths, combos, month) for t in tilts]
        d = {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}
    else:
        d = _search(cfg, tilts[::5], azimuths[np.isclose(azimuths % (3 * AZIMUTH_STEP), 0)] if len(azimuths) > 1 else azimuths,
                    combos, month)
        found = [minimum(d, key) for key in keys]
        if found[0] is not None and len(tilts) * len(azimuths) > 1:
            fine = []
            for key, i in zip(keys, found):
                main = key == OBJECTIVE                     # objective: every tilt; the comparisons: only near their best tilt
                near_t = tilts if main else tilts[abs(tilts - d["tilt"][i]) < 5]
                near_a = azimuths[abs(azimuths - d["azimuth"][i]) <= (1 if main else 2) * AZIMUTH_STEP]
                keep = {}                                   # the best arrangements, and the best one of every series length
                for j in np.argsort(np.where(d["feasible"], d[key], np.inf), kind="stable")[:d["feasible"].sum()]:
                    n = d["series"][j]
                    if len(keep) < 25 or (main and all(n != k[0] for k in keep)):
                        keep[n, d["per_row"][j]] = 1
                fine.append(_search(cfg, near_t, near_a, list(keep), month))
            d = {k: np.concatenate([d[k], *(f[k] for f in fine)]) for k in d}
    if not d["feasible"].any():
        return dict(best=None, table=[], all=d, warnings=warnings + ["NO FEASIBLE DESIGN"] + _reasons(cfg, d))
    best = take(d, minimum(d, OBJECTIVE))
    rho = fluid(cfg, sum(loop(cfg)) / 2)[0]
    warnings = warnings + shading_warning(cfg, best["tilt"], best["azimuth"], best["pitch"]) + pump_warning(cfg, best["flow"] / rho, best["dp"], rho)

    # design alternatives: the cheapest field of every series length, then the fields that are best in one other quantity
    table = []
    for n in np.unique(d["series"]):
        sel = d["series"] == n
        i = minimum(d, OBJECTIVE, sel)
        if i is not None:
            table.append({**take(d, i), "label": f"best with {n:.0f} in series"})
        else:
            table.append({"series": float(n), "feasible": False,
                          "label": f"{n:.0f} in series: " + _reasons(cfg, {k: v[sel] for k, v in d.items()})[0]})
    table.append({**best, "label": "lowest cost per year"})
    table += [{**take(d, minimum(d, key)), "label": name} for name, key in SINGLE.items() if compare]
    return dict(best=best, table=table, all=d, warnings=warnings)


def _reasons(cfg, d):
    p, l = cfg["process"], cfg["land"]
    thermal_ok = ~(d["too_cold"] | d["too_hot"])
    out = []
    overlap = f"the row spacing of {d['pitch'][0]:g} m is shorter than one row seen from above, so the rows would overlap"
    if d["overlap"].all():
        out.append(overlap)
    elif d["too_cold"].all():
        out.append(f"outlet {p['outlet_C']:g} C cannot be reached even at the minimum collector flow")
    elif d["too_hot"].all():
        out.append("collector flow would exceed its upper limit")
    elif not thermal_ok.any():
        out.append("collector flow outside its limits")
    elif d["overlap"][thermal_ok].all():
        out.append(overlap)
    elif d["no_space"][thermal_ok].all():
        need = d["land_m2"][thermal_ok].min()
        out.append(f"does not fit on the available {l['available_width_m']:g} x {l['available_depth_m']:g} m "
                   f"(smallest field needs {need:.0f} m2)")
    elif d["too_fast"][thermal_ok].all():
        out.append(f"the main pipe would have to be larger than DN {config.pipes()['DN'][-1]:.0f}, the largest in data/pipes.csv")
    else:
        out.append("load, land and pressure limits cannot be met together")
    return out


def profile(cfg, best):
    """Temperature after each collector of a string at design conditions, and each collector's efficiency."""
    _, cp, _ = fluid(cfg, sum(loop(cfg)) / 2)
    T = string_profile(cfg, best["T_field_in"], best["S"], best["Ta"], best["m_string"] * cp, best["series"])
    q = best["m_string"] * cp * np.diff(T)
    return T, q, q / (best["G"] * cfg["collector"]["area_m2"])
