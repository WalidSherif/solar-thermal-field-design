"""Checks of the program against hand calculations, the collector certificate and published examples.

The "expected" numbers are worked out here with plain arithmetic only. They do not call the
functions they are checking, so a mistake in the model cannot hide in the check.
"""
from math import acos, asin, cos, degrees, exp, log, log10, pi, radians, sin

import numpy as np

from .. import config
from ..calculation import design, hydraulics, solar, thermal


def run(cfg=None):
    """Returns rows (group, check, expected, program, unit, tolerance, passed)."""
    base = config.load() if cfg is None else cfg
    rows = []

    def add(group, name, expected, got, unit="", tol=0.005):
        expected, got = float(expected), float(got)
        rows.append((group, name, expected, got, unit, tol, abs(got - expected) <= tol * max(abs(expected), 1e-9)))

    set_ = lambda **k: config.with_changes(base, {n.replace("__", "."): v for n, v in k.items()})
    lin = set_(collector__eta0=0.751, collector__a1=4.999, collector__a2=0.0, collector__area_m2=2.24,
               collector__width_m=1.222, collector__length_m=1.992, collector__pressure_drop_model="geometry",
               collector__riser_count=10, collector__riser_inner_mm=7.0, collector__manifold_inner_mm=16.0,
               fluid__type="water")

    # 1 ---- collector certificate 011-7S1941 F, Wunder ALS 2512, power at 850 W/m2 beam + 150 W/m2 diffuse (Kd = 0.99)
    als = set_(collector__eta0=0.726, collector__a1=3.74, collector__a2=0.006, collector__area_m2=2.42)
    G = 850 + 0.99 * 150
    for dT, watt in [(0, 1755), (10, 1663), (30, 1470), (50, 1266), (70, 1051), (109, 597)]:
        add("Collector certificate", f"Power at Tm-Ta = {dT} K", watt,
            G * 2.42 * thermal.efficiency(als, G, 30 + dT, 30), "W", 0.005)

    # 2 ---- evacuated tube collector Kingspan DF100-2, G = 900, Ta = 30
    tube = set_(collector__eta0=0.773, collector__a1=1.43, collector__a2=0.0059, collector__area_m2=2.15)
    add("Evacuated tube", "Efficiency at Tm = 60 C", 0.719, thermal.efficiency(tube, 900, 60, 30))
    add("Evacuated tube", "Efficiency at Tm = 90 C", 0.654, thermal.efficiency(tube, 900, 90, 30))
    add("Evacuated tube", "Heat at Tm = 60 C", 1390, 900 * 2.15 * thermal.efficiency(tube, 900, 60, 30), "W")
    add("Evacuated tube", "Heat at Tm = 90 C", 1270, 900 * 2.15 * thermal.efficiency(tube, 900, 90, 30), "W")

    # 3 ---- solar geometry
    delta = 23.45 * sin(radians(360 * (284 + 355) / 365))                 # 21 December
    alt = degrees(asin(sin(radians(30.05)) * sin(radians(delta)) + cos(radians(30.05)) * cos(radians(delta)) * cos(radians(45))))
    azm = -degrees(asin(cos(radians(delta)) * sin(radians(45)) / cos(radians(alt))))
    a, g = solar.sun_position(30.05, 355, 9)
    add("Solar geometry", "Altitude, Cairo 21 Dec 09:00", alt, a, "deg")
    add("Solar geometry", "Azimuth, Cairo 21 Dec 09:00", azm, g, "deg")
    d = radians(23.45 * sin(radians(360 * (284 + 288) / 365)))            # 15 October, 10:00, Alexandria, tilt 30
    ct = cos(radians(31.2 - 30)) * cos(d) * cos(radians(30)) + sin(radians(31.2 - 30)) * sin(d)
    a, g = solar.sun_position(31.2, 288, 10)
    add("Solar geometry", "Incidence angle, Alexandria 15 Oct 10:00", degrees(acos(ct)),
        degrees(acos(float(solar.cos_incidence(a, g, 30, 0)))), "deg")
    add("Solar geometry", "Tilt for normal incidence at noon 21 Dec, Alexandria", 31.2 + 23.45,
        90 - solar.sun_position(31.2, 355, 12)[0], "deg")

    # 4 ---- row spacing (L = 2 m, 30 deg, Alexandria, 21 December)
    def pitch(hour):
        w, la = radians(15 * (hour - 12)), radians(31.2)
        s = sin(la) * sin(radians(-23.45)) + cos(la) * cos(radians(-23.45)) * cos(w)
        south = sin(la) * cos(radians(-23.45)) * cos(w) - cos(la) * sin(radians(-23.45))    # cos(alt) cos(azimuth)
        return 2 * cos(radians(30)) + 2 * sin(radians(30)) * south / s
    sheet = set_(site__city="Alexandria", collector__length_m=2.0, orientation__shading_month=12,
                 orientation__shading_day=21, orientation__min_aisle_m=0.0)
    for label, h0, h1, h in (("noon", 12, 12, 12), ("09:00-15:00", 9, 15, 9)):
        c = config.with_changes(sheet, {"orientation.shading_start_h": h0, "orientation.shading_end_h": h1})
        add("Row spacing", f"Spacing D without shading, {label}", pitch(h),
            solar.required_pitch(c, 30.0, 0.0), "m")
    P = pitch(9)
    a, g = solar.sun_position(31.2, 355, 9)
    add("Row spacing", "Shaded part of a row at 90 % of that spacing, 09:00", 0.10,
        solar.shaded_fraction(a, g, 30, 0, 0.9 * P, 2.0))

    # 5 ---- clear-sky irradiance on a tilted plane: Cairo, 15 October, noon, tilt 34 south
    n = 288
    A = 1160 + 75 * sin(radians(360 * (n - 275) / 365))
    k = 0.174 + 0.035 * sin(radians(360 * (n - 100) / 365))
    C = 0.095 + 0.04 * sin(radians(360 * (n - 100) / 365))
    dn = 23.45 * sin(radians(360 * (284 + n) / 365))
    al = 90 - 30.05 + dn
    IB = A * exp(-k / sin(radians(al)))
    IC = IB * cos(radians(90 - al - 34)) + C * IB * (1 + cos(radians(34))) / 2 \
        + 0.2 * IB * (sin(radians(al)) + C) * (1 - cos(radians(34))) / 2
    sky = dict(zip(("altitude", "azimuth"), solar.sun_position(30.05, n, np.array([12.0]))))
    sky["beam"], sky["diffuse"] = solar.clear_sky(n, sky["altitude"])
    sky["ghi"] = sky["beam"] * solar.sin(sky["altitude"]) + sky["diffuse"]
    add("Tilted irradiance", "I_C, Cairo 15 Oct noon, 34° tilt", IC,
        solar.tilted(set_(site__albedo=0.2), sky, 34.0, 0.0, 10.0)["G"][0], "W/m2")

    # 6 ---- three collectors in series (2.24 m2, eta0 = 0.751, a1 = 4.999, a2 = 0): S = 900 W/m2, Ta = 30, inlet 50 C, 0.05 kg/s, cp = 4185
    T, mc = 50.0, 0.05 * 4185
    for i in range(3):
        Q = 2.24 * (0.751 * 900 - 4.999 * (T - 30)) / (1 + 2.24 * 4.999 / (2 * mc))
        T += Q / mc
        add("Series string", f"Outlet of collector {i + 1}", T,
            thermal.string_outlet(lin, 50.0, 900.0, 30.0, mc, i + 1), "C", 0.0005)
    m, _, _ = thermal.flow_for_outlet(lin, 50.0, T, 900.0, 30.0, 3, 0.001, 1.0, 4185)
    add("Series string", "Flow that gives this outlet temperature", 0.05, m, "kg/s", 0.001)
    # Oonk et al. (1979), Duffie and Beckman: N equal collectors in series written as one collector
    AF = 2.24 * 4.999 / (1 + 2.24 * 4.999 / (2 * mc))                      # A FR UL, from the mean-temperature a1
    K = AF / mc
    FT = 2.24 * 0.751 / (1 + 2.24 * 4.999 / (2 * mc))
    for n in (3, 7):
        factor = (1 - (1 - K) ** n) / (n * K)
        gain = n * factor * (FT * 900 - AF * (50 - 30))
        add("Series string", f"Outlet of {n} in series, Oonk et al. (1979)", 50 + gain / mc,
            thermal.string_outlet(lin, 50.0, 900.0, 30.0, mc, n), "C", 0.0005)
    near = config.with_changes(lin, {"collector.a2": 1e-9})
    m2, _, _ = thermal.flow_for_outlet(near, 50.0, T, 900.0, 30.0, 3, 0.001, 1.0, 4185)
    add("Series string", "Same flow from the iterative (a2 > 0) solver", 0.05, m2, "kg/s", 0.001)

    # 7 ---- hydraulics: 3.2 L/s of water at 65 C in 100 m of DN 65; one collector at its nominal 120 L/h
    rho, mu = (983.2 + 977.8) / 2, (0.467 + 0.404) / 2 * 1e-3
    v = 0.0032 / (pi / 4 * 0.0627 ** 2)
    Re = rho * v * 0.0627 / mu
    f = 0.25 / log10(0.045 / 62.7 / 3.7 + 5.74 / Re ** 0.9) ** 2
    add("Hydraulics", "Friction in 100 m DN 65 at 3.2 L/s", f * 100 / 0.0627 * rho * v ** 2 / 2,
        hydraulics.friction(0.0032, 0.0627, 100, rho, mu, 0.045e-3)[0], "Pa")
    V = 120 / 3.6e6                                                       # riser Re = 1400, so laminar
    vr = V / 10 / (pi / 4 * 0.007 ** 2)                                    # laminar risers: 32 mu L v / d^2
    vm = V / (pi / 4 * 0.016 ** 2)
    Rm = rho * vm * 0.016 / mu
    fm = 0.25 / log10(1.5e-6 / 0.016 / 3.7 + 5.74 / Rm ** 0.9) ** 2
    dp = 32 * mu * 1.992 * vr / 0.007 ** 2 + 1.5 * rho * vr ** 2 / 2 \
        + fm * 2 * 1.222 / 0.016 * rho * vm ** 2 / 2 * (1 / 3 + 1 / 20 + 1 / 600) + 2 * rho * vm ** 2 / 2
    add("Hydraulics", "Collector tubes at 120 L/h (geometry option)", dp, hydraulics.collector_dp(lin, V * rho, 65.0), "Pa")

    # field of 17 x 3 strings, pipes chosen for 1.2 m/s, and the same field at 80 % flow: same pipes, so friction in the DN 65 main falls almost with the square
    piping = dict(main_elbows=8, K_elbow=0.9, K_check_valve=2.5, K_strainer=3.0, K_ball_valve=0.1,
                  plant_distance_m=20, roughness_mm=0.045, max_velocity_ms=1.2, min_DN=20)
    land = dict(header_space_m=1.5, gap_between_collectors_m=0.05, gap_between_strings_m=0.5)
    pipes = config.with_changes(lin, {f"piping.{k}": v for k, v in piping.items()} | {f"land.{k}": v for k, v in land.items()})
    full = hydraulics.network(pipes, 0.0625, 11, 3, 17, 3.71, 14.5, 50, 80)
    part = hydraulics.network(pipes, 0.0500, 11, 3, 17, 3.71, 14.5, 50, 80, full["sizes"])
    def main_loss(q):
        v = q / rho / (pi / 4 * 0.0627 ** 2)
        Re = rho * v * 0.0627 / mu
        f = 0.25 / log10(0.045 / 62.7 / 3.7 + 5.74 / Re ** 0.9) ** 2
        length = 2 * 20 + 3 * 14.5 - 0.55 + 2 * 1.5 + 16 * 3.71
        return (f * length / 0.0627 + 8 * 0.9 + 2.5 + 3.0 + 4 * 0.1) * rho * v ** 2 / 2
    add("Hydraulics", "Main pipe and fittings at design flow", main_loss(0.0625 * 51), full["dp_main"], "Pa")
    add("Hydraulics", "Same pipes at 80 % flow (fixed field)", main_loss(0.0500 * 51), part["dp_main"], "Pa")
    # headers in reverse return: follow the water through every row and take the longest path
    def header_path(n):
        flow = lambda k: k / n * 0.0625 * 51 / rho                         # k rows together
        def loss(q):
            v = q / (pi / 4 * 0.0627 ** 2)
            Re = rho * v * 0.0627 / mu
            return 0.25 / log10(0.045 / 62.7 / 3.7 + 5.74 / Re ** 0.9) ** 2 * 3.71 / 0.0627 * rho * v ** 2 / 2
        return max(sum(loss(flow(n - i)) for i in range(1, row + 1)) + sum(loss(flow(i)) for i in range(row + 1, n))
                   for row in range(n))
    add("Hydraulics", "Headers in reverse return, 17 rows", header_path(17), full["dp_header"], "Pa", 0.05)

    # 8 ---- complete field: the current inputs, recalculated by hand from the irradiance onwards
    best = design.optimise(base)["best"]
    p, c = base["process"], base["collector"]
    if best and base["fluid"]["type"] == "water":
        Tm = (p["feed_inlet_C"] + p["outlet_C"]) / 2 + p["exchanger_approach_K"]
        # m cp dT = A [eta0 S - a1 (T - Ta) - a2 (T - Ta)^2] dN, summed in 1000 small temperature steps (trapezium rule)
        x = np.linspace(best["T_field_in"], best["T_field_out"], 1001) - best["Ta"]
        slow = 1 / (c["eta0"] * best["S"] - c["a1"] * x - c["a2"] * x ** 2)
        need = best["heat_W"] / (p["outlet_C"] - p["feed_inlet_C"]) / c["area_m2"] \
            * sum((slow[1:] + slow[:-1]) / 2 * (x[1] - x[0]))
        add("Complete design", "Number of collectors for this heat output", need, best["collectors"], "", 0.005)
        profile, qs, _ = design.profile(base, best)
        add("Complete design", "Outlet of the marched string", best["T_field_out"], profile[-1], "C", 0.0005)
        add("Complete design", "Energy balance: collectors = process heat + pipe loss",
            best["heat_W"] + best["pipe_loss_W"], qs.sum() * best["parallel"], "W", 0.001)
        add("Complete design", "Pump power = dp x V / efficiency",
            best["dp"] * best["flow"] / float(thermal.fluid(base, Tm)[0])
            / base["pump"]["pump_efficiency"] / base["pump"]["motor_efficiency"], best["pump_W"], "W", 0.001)
    # the search of the studies skips combinations: compare it with the calculation of every combination
    every = design.optimise(base, full=True)["best"]
    if best and every:
        add("Optimization", "Lowest annual cost, all combinations", every["cost_year"] / 1000, best["cost_year"] / 1000, "1000 EGP", 0.002)
        add("Optimization", "Collectors of that field", every["collectors"], best["collectors"], "", 0.03)
    # 9 ---- weather file against NASA's own 2001-2025 climatology for Cairo (independent average)
    nasa = [3.4531, 4.2442, 5.5603, 6.6005, 7.4414, 7.9829, 7.782, 7.1462, 6.2998, 4.9836, 3.7831, 3.2042]
    w = config.weather("Cairo")["GHI"].sum(1) / 1000
    add("Weather data", "Cairo annual mean of daily GHI", np.mean(nasa), w.mean(), "kWh/m2 day", 0.02)
    return rows


def text(rows):
    out, group = [], None
    for g, name, e, got, unit, tol, ok in rows:
        if g != group:
            out.append(f"\n{g}")
            group = g
        out.append(f"  {'PASS' if ok else 'FAIL'}  {name:<62}{e:>12.4g}{got:>12.4g} {unit:<11} (limit {100 * tol:g} %)")
    bad = sum(not r[-1] for r in rows)
    head = f"  {'':4}  {'':<62}{'by hand':>12}{'program':>12}"
    return "\n".join([head, *out, "", f"{len(rows) - bad} of {len(rows)} checks passed"])
