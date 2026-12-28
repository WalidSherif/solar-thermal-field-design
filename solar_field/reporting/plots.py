"""All figures. Every function takes results and returns a matplotlib Figure - nothing is typed in by hand."""
import numpy as np
from matplotlib.figure import Figure
from matplotlib.patches import Circle, Polygon, Rectangle

from .. import config
from ..calculation import design, simulate, solar

BLUE, ORANGE, DARK = "#257de0", "#f47230", "#3a4250"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUES = ["#eaf2fc", "#a9cbf4", "#5e9fe8", "#257de0", "#154f94"]


def new(rows, cols, size, title=None):
    fig = Figure(figsize=size, layout="constrained", facecolor="white")
    axes = fig.subplots(rows, cols, squeeze=False)
    for ax in axes.flat:
        style(ax)
    if title:
        fig.suptitle(title, fontsize=13, color=INK, x=0.01, ha="left", fontweight="bold")
    return fig, axes


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#b5b5b5")
    ax.tick_params(colors=MUTED, labelsize=8.5)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)


def label(ax, title, x="", y=""):
    ax.set_title(title, fontsize=10, color=INK, loc="left")
    ax.set_xlabel(x, fontsize=9, color=MUTED)
    ax.set_ylabel(y, fontsize=9, color=MUTED)


def case_text(cfg):
    s, p = cfg["site"], cfg["process"]
    return (f"{s['city']}, {config.MONTHS[int(s['month']) - 1]}, {p['heat_load_kW']:g} kW, "
            f"{p['feed_inlet_C']:g} to {p['outlet_C']:g} °C")


def system(cfg):
    """Schematic of the whole system before the design, drawn like a thermodynamic cycle: components, state points, heat and work."""
    W, H, k = 62.7, 38.6, 1.5                                                # canvas in tenths of an inch of the printed page, k = size on screen / size in print
    fig = Figure(figsize=(k * W / 10, k * H / 10 + 0.5), facecolor="white")
    ax = fig.add_axes((0, 0, 1, k * H / 10 / (k * H / 10 + 0.5)))
    fig.suptitle(f"Overall system before the design   ({case_text(cfg)})", fontsize=13, x=0.01, ha="left", fontweight="bold", color=INK)
    top, low = 28.0, 8.0                                                     # height of the upper and the lower pipe

    def text(x, y, s, size=9, **o):
        ax.text(x, y, s, fontsize=k * size, fontfamily="cmr10", math_fontfamily="cm",
                **{"color": "black", "ha": "center", "va": "center", "linespacing": 1.25, "zorder": 9, **o})

    def line(*xy, color="black", lw=0.9, z=2, **o):
        ax.plot(*zip(*xy), color=color, lw=k * lw, solid_joinstyle="miter", solid_capstyle="butt", zorder=z, **o)

    def pipe(*xy, color):
        line(*xy, color=color, lw=1.6)

    def box(x, y, w, h, s="", z=4):
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc="white", ec="black", lw=k * 0.9, zorder=z))
        text(x, y, s)

    def water(x, y, direction, color):                                       # direction of the water
        dx, dy = {"right": (0.8, 0), "left": (-0.8, 0), "up": (0, 0.8), "down": (0, -0.8)}[direction]
        ax.annotate("", (x + dx, y + dy), (x - dx, y - dy), zorder=3, arrowprops=dict(arrowstyle="-|>", color=color, lw=0, mutation_scale=k * 11, shrinkA=0, shrinkB=0))

    def energy(a, b, s="", at=(0, 0), size=7, **o):                        # heat or work
        ax.annotate("", b, a, zorder=6, arrowprops=dict(arrowstyle="simple,head_width=1,head_length=0.9,tail_width=0.36", fc="black", ec="none",
                                                        mutation_scale=k * size, shrinkA=0, shrinkB=0))
        text(*at, s, 10.5, **{"ha": "left", **o})

    def state(x, y, n, dy=2.35):                                             # numbered state point, temperatures are in the results
        ax.add_patch(Circle((x, y), 1.05, fc="white", ec="black", lw=k * 0.8, zorder=7))
        text(x, y - 0.03, str(n), 8.5)
        text(x, y + dy, f"$T_{n}$", 10.5)

    ax.add_patch(Rectangle((1.8, 3.6), 54.6, 29.0, fc="none", ec="#555555", lw=k * 0.8, ls=(0, (6, 4))))
    text(39.4, 4.8, "System boundary", 8, color="#555555")

    # collector loop: exchanger - 1 - pump - 2 - collector field - 3 - cooler - 4 - exchanger
    pipe((33, 18), (33, low), (5.2, low), (5.2, 15), color=BLUE)
    pipe((14.8, 22), (14.8, top), (33, top), (33, 18), color=ORANGE)
    # process water: 5 - exchanger - 6 - backup heater - 7
    pipe((61.4, low), (38, low), (38, 18), color=BLUE)
    pipe((38, 18), (38, top), (61.9, top), color=ORANGE)

    # collector field: N_p parallel strings of N_s collectors in series, cold header on the left, hot header on the right
    box(10, 18.5, 13, 9.4, z=1)
    pipe((5.2, 13.8), (5.2, 21.5), color=BLUE)
    pipe((14.8, 15.1), (14.8, 23.2), color=ORANGE)
    for y in (21.5, 19.3, 15.1):
        line((5.2, y), (14.8, y))
        for x in (6.1, 8.2, 12.1):
            ax.add_patch(Rectangle((x, y - 0.6), 1.8, 1.2, fc="white", ec="black", lw=k * 0.8, zorder=5))
        text(11.05, y + 0.02, r"$\cdots$", 9, bbox=dict(fc="white", ec="none", pad=0.6))
    text(10, 17.3, r"$\vdots$", 10)
    text(11.2, 12.3, "Collector field")
    text(11.2, 10.6, r"$N = N_s \times N_p$")

    # pump, expansion vessel, cooler, heat exchanger, backup heater
    ax.add_patch(Circle((18.4, low), 1.75, fc="white", ec="black", lw=k * 0.9, zorder=5))
    ax.add_patch(Polygon([(16.65, low), (19.27, low + 1.52), (19.27, low - 1.52)], fc="white", ec="black", lw=k * 0.8, zorder=6))
    text(18.4, 11.2, "Pump")
    line((24, low), (24, 11.0), z=1)
    ax.add_patch(Circle((24, 12.0), 1.25, fc="white", ec="black", lw=k * 0.9, zorder=5))
    line((22.75, 12.0), (25.25, 12.0), z=6)
    text(24, 15.4, "Expansion\nvessel")
    box(24, top, 5.4, 3.6, "Cooler")
    box(35.5, 18, 10.4, 8.4, z=1)
    for x in (33, 38):
        line((x, 14.8), (x, 21.2), color="white", lw=4, z=2.5)
        side, y = 0.85 * np.array([0, 1, -1, 1, -1, 1, -1, 0]), np.linspace(14.8, 21.2, 8)
        for part, col in ((slice(0, 5), BLUE), (slice(4, 8), ORANGE)):
            line(*zip(x + side[part], y[part]), color=col, lw=1.4, z=3)
    energy((34.2, 17.4), (36.9, 17.4), size=6)
    text(35.5, 19.3, r"$\dot Q$", 10.5)
    text(44.4, 18, "Heat\nexchanger")
    box(47.4, top, 5.6, 4.2, "Backup\nheater")

    state(29.2, low, 1, -2.35)
    state(11.6, low, 2, -2.35)
    state(17.9, top, 3)
    state(29.9, top, 4)
    state(49.5, low, 5, -2.35)
    state(41.4, top, 6)
    state(53.3, top, 7)
    for x, y, way, col in ((5.2, 11.0, "up", BLUE), (26.6, low, "left", BLUE), (14.8, 25.9, "up", ORANGE), (33, 24.8, "down", ORANGE), (38, 24.8, "up", ORANGE),
                           (43.6, low, "left", BLUE), (58.6, low, "left", BLUE), (61.6, top, "right", ORANGE)):
        water(x, y, way, col)
    text(26.6, low + 1.7, r"$\dot m_{total}$", 10.5)
    text(43.6, low + 1.7, r"$\dot m_{total}$", 10.5)
    text(59.8, 24.6, "Hot water\nto process", 8.5)
    text(59.8, 10.6, "Feed water", 8.5)

    # heat and work through the boundary
    ax.add_patch(Circle((3.2, 36.2), 1.15, fc="white", ec=ORANGE, lw=k * 1.1, zorder=5))
    for a in np.arange(0, 2 * np.pi, np.pi / 4):
        line(*((3.2 + r * np.cos(a), 36.2 + r * np.sin(a)) for r in (1.5, 2.1)), color=ORANGE, lw=1.0)
    energy((4.1, 33.9), (7.4, 23.5), r"$\dot Q_{solar} = G\,A_c\,N$", (6.0, 36.6))
    energy((11.3, 23.5), (11.3, 35.0), r"$\dot Q_{loss}$", (12.3, 34.1))
    energy((24, 29.9), (24, 35.0), r"$\dot Q_{cooler}$", (25.0, 34.1))
    energy((47.4, 35.2), (47.4, 30.2), r"$\dot Q_{aux}$", (48.4, 34.1))
    energy((18.4, 0.6), (18.4, 6.1), r"$\dot W_{pump}$", (19.4, 1.9))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    return fig


def layout(cfg, b):
    """Dimensioned plan of the field, one string in detail and a section through two rows."""
    fig = Figure(figsize=(13, 9.2), layout="constrained", facecolor="white")
    grid = fig.add_gridspec(2, 2, width_ratios=[1.75, 1], height_ratios=[1, 1])
    ax, det, sec = fig.add_subplot(grid[:, 0]), fig.add_subplot(grid[0, 1]), fig.add_subplot(grid[1, 1])
    fig.suptitle(f"Field layout: {b['collectors']:.0f} collectors = {b['parallel']:.0f} parallel strings × "
                 f"{b['series']:.0f} in series   ({case_text(cfg)})", fontsize=13, x=0.01, ha="left",
                 fontweight="bold", color=INK)
    c, l = cfg["collector"], cfg["land"]
    n, S, R = int(b["series"]), int(b["per_row"]), int(b["rows"])
    step, w = c["width_m"] + l["gap_between_collectors_m"], c["width_m"]
    h, P, W, D = c["length_m"] * float(solar.cos(b["tilt"])), b["pitch"], b["width"], b["depth"]
    stub, edge = l["header_space_m"], l["edge_margin_m"]
    xc, xh, xr, off = -stub, W + stub, W + stub + 0.6 * edge, min(0.35, (P - h) / 4)     # xr = return main
    dim = dict(arrowstyle="<->", color=INK, lw=0.9, shrinkA=0, shrinkB=0)

    ax.add_patch(Rectangle((-stub - edge, -edge), W + 2 * (stub + edge), D + 2 * edge, fc="none", ec=MUTED, lw=1, ls="--",
                           label="Land boundary"))
    for r in range(R):
        y = r * P
        ax.plot([xc, (S - 1) * b["string_width"]], [y - off] * 2, color=BLUE, lw=1)
        ax.plot([n * step, xh], [y + h + off] * 2, color=ORANGE, lw=1)
        for s in range(S):
            x0 = s * b["string_width"]
            for k in range(n):
                ax.add_patch(Rectangle((x0 + k * step, y), w, h, fc="#3d5a80" if s % 2 == 0 else "#6b8cae",
                                       ec="white", lw=0.3))
    top = (R - 1) * P + h + off
    pump = (xc, -7.0)
    ax.plot([xc, xc], [pump[1], (R - 1) * P - off], color=BLUE, lw=2.6, label="Cold supply")
    ax.plot([xh, xh, xr, xr, xc + 7], [h + off, top, top, pump[1], pump[1]], color=ORANGE, lw=2.6,
            label="Hot return (reverse return)")
    ax.plot([xc, xc + 3.6], [pump[1]] * 2, color=BLUE, lw=2.6)
    ax.plot(*pump, "o", ms=17, mfc="white", mec=INK, mew=1.4, zorder=5)
    ax.plot(pump[0], pump[1] + 0.1, "^", ms=8, color=INK, zorder=6)
    ax.annotate("Pump", (pump[0] - 1.6, pump[1]), ha="right", va="center", fontsize=9)
    ax.add_patch(Rectangle((xc + 3.6, pump[1] - 1.5), 3.6, 3, fc="#f0f0f0", ec=INK, zorder=5))
    ax.annotate("HX", (xc + 5.4, pump[1]), ha="center", va="center", fontsize=8, zorder=6)
    ax.add_patch(Rectangle((xc + 12, pump[1] - 1.1), 6.4, 2.2, fc="#f0f0f0", ec=INK, zorder=5))
    ax.annotate("Cooler", (xc + 15.2, pump[1]), ha="center", va="center", fontsize=8, zorder=6)
    ax.plot([xc + 1.9] * 2, [pump[1], pump[1] - 2], color=INK, lw=1)
    ax.plot(xc + 1.9, pump[1] - 2.6, "o", ms=9, mfc="white", mec=INK, mew=1.2, zorder=5)
    ax.annotate("EV", (xc + 0.7, pump[1] - 2.7), ha="right", va="center", fontsize=8)
    names = " and ".join(f"DN {d}" for d in dict.fromkeys((f"{b['DN_row']:.0f}", f"{b['DN_along']:.0f}")))
    ax.annotate(f"Mains and headers DN {b['DN_main']:.0f}, row pipes {names}, string connections DN {b['DN_string']:.0f}\n"
                f"HX = heat exchanger, EV = expansion vessel and safety valves; plant room {cfg['piping']['plant_distance_m']:g} m away",
                (xc + 4.2, pump[1] - 3.5), fontsize=8.5, color=MUTED, va="center")
    # dimensions
    ax.annotate("", (0, top + 2.2), (W, top + 2.2), arrowprops=dim)
    ax.text(W / 2, top + 2.6, f"{W:.1f} m", ha="center", va="bottom", fontsize=10)
    ax.annotate("", (-4.8, 0), (-4.8, D), arrowprops=dim)
    ax.text(-5.3, D / 2, f"{D:.1f} m", ha="right", va="center", rotation=90, fontsize=10)
    if R > 1:
        ax.annotate("", (xh + 2.6, 0), (xh + 2.6, P), arrowprops=dim)
        ax.text(xh + 3.2, P / 2, f"D = {P:.2f} m", va="center", fontsize=9)
    # north arrow (page "up" is the back of the rows)
    g = np.radians(b["azimuth"])
    o = np.array([xh + 7.5, top - 4])
    v = 3.6 * np.array([-np.sin(g), np.cos(g)])
    ax.annotate("", o + v, o - v, arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.6))
    ax.text(*(o + 1.35 * v), "N", ha="center", va="center", fontsize=12, fontweight="bold")
    ax.text(o[0], o[1] - 5.4, f"rows face\n{facing(b['azimuth'])}", ha="center", va="top", fontsize=9, color=MUTED)
    ax.set_title(f"Plan: {R} rows × {S} strings per row, land {b['site_width']:.1f} × {b['site_depth']:.1f} m "
                 f"incl. header strips and {edge:g} m margin", fontsize=10.5, loc="left")
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.01), ncol=3, frameon=False, fontsize=9)
    ax.set_xlim(-9.5, xh + 13)
    ax.set_ylim(pump[1] - 5, top + 5)
    ax.set_aspect("equal")
    ax.axis("off")

    # one string
    for k in range(n):
        det.add_patch(Rectangle((k * step, 0), w, c["length_m"], fc="#3d5a80", ec="white"))
        det.text(k * step + w / 2, c["length_m"] / 2, str(k + 1), color="white", ha="center", va="center", fontsize=9)
    e = (n - 1) * step + w
    arrow = lambda a, z, col: det.annotate("", z, a, arrowprops=dict(arrowstyle="-|>", color=col, lw=2.2))
    arrow((-1.6, 0.15), (0, 0.15), BLUE)
    arrow((e, c["length_m"] - 0.15), (e + 1.6, c["length_m"] - 0.15), ORANGE)
    det.text(-0.15, c["length_m"] / 2 + 0.1, f"{b['T_field_in']:.1f} °C", ha="right", va="bottom", color=INK, fontsize=9)
    det.text(e + 0.8, c["length_m"] + 0.25, f"{b['T_field_out']:.1f} °C", ha="center", va="bottom", fontsize=9)
    det.annotate("", (0, -0.9), (e, -0.9), arrowprops=dim)
    det.text(e / 2, -1.1, f"{e:.2f} m", ha="center", va="top", fontsize=9)
    det.text(e / 2, -2.4, f"{b['flow_Lh']:.0f} L/h per string, connection DN {b['DN_string']:.0f}", ha="center",
             va="top", fontsize=9, color=MUTED)
    det.set_xlim(-2.4, e + 2.4)
    det.set_ylim(-4, c["length_m"] + 1.8)
    det.set_aspect("equal")
    det.axis("off")
    det.set_title(f"One series string ({n} × {c['name']})", fontsize=10.5, loc="left")

    # section through two rows with the critical shadow line
    L, t = c["length_m"], np.radians(b["tilt"])
    for x in (0, P):
        sec.plot([x, x + L * np.cos(t)], [0, L * np.sin(t)], color="#3d5a80", lw=5, solid_capstyle="butt")
        sec.plot([x + L * np.cos(t)] * 2, [0, L * np.sin(t)], color=MUTED, lw=1.2)
    sec.axhline(0, color=MUTED, lw=1)
    sec.plot([L * np.cos(t), P], [L * np.sin(t), 0], color=ORANGE, lw=1.2, ls="--")
    o = cfg["orientation"]
    sec.text(P / 2, L * np.sin(t) + 0.62,
             f"dashed: lowest sun ray of the shading criterion\n({o['shading_day']:g} "
             f"{config.MONTHS[int(o['shading_month']) - 1]}, {o['shading_start_h']:g}:00-{o['shading_end_h']:g}:00 solar time)",
             fontsize=8.5, color=MUTED, ha="center", va="center")
    sec.text(0.62, 0.09, f"{b['tilt']:.0f}°", fontsize=9)
    sec.text(L * np.cos(t) / 2 - 0.12, L * np.sin(t) / 2 + 0.12, f"{L:.2f} m", fontsize=9, ha="right")
    sec.annotate("", (0, -0.35), (P, -0.35), arrowprops=dim)
    sec.text(P / 2, -0.45, f"row spacing D = {P:.2f} m", ha="center", va="top", fontsize=9)
    sec.set_xlim(-0.6, P + L + 0.2)
    sec.set_ylim(-1, L * np.sin(t) + 1.1)
    sec.set_aspect("equal")
    sec.axis("off")
    sec.set_title("Section through two rows", fontsize=10.5, loc="left")
    return fig


def facing(a):
    return "due south" if abs(a) < 0.5 else f"{abs(a):.0f}° {'west' if a > 0 else 'east'} of south"


def design_point(cfg, b):
    """Temperature and efficiency along the string, pressure drop and cost split."""
    fig, ax = new(2, 2, (11, 7), f"Selected design ({case_text(cfg)})")
    T, q, eta = design.profile(cfg, b)
    k = np.arange(len(T))
    a = ax[0, 0]
    a.plot(k, T, "o-", color=ORANGE, lw=2, ms=6)
    a.annotate(f"{T[0]:.1f} °C", (0, T[0]), (6, -12), textcoords="offset points", fontsize=9)
    a.annotate(f"{T[-1]:.1f} °C", (k[-1], T[-1]), (-6, 4), textcoords="offset points", ha="right", fontsize=9)
    label(a, "Water temperature along one string", "after collector number", "°C")
    a.set_xticks(k[::2])
    a.margins(y=0.15)
    a = ax[0, 1]
    a.bar(k[1:], 100 * eta, width=0.7, color=BLUE)
    label(a, "Efficiency of each collector in the string", "collector number", "% of tilted irradiance")
    a.set_xticks(k[1:])
    a = ax[1, 0]
    names = ["Heat exchanger + balancing", "Mains and fittings", "Headers", "Row pipes", "String connections", "Collectors"]
    vals = [b[x] / 1000 for x in ("dp_fixed", "dp_main", "dp_header", "dp_row", "dp_connection", "dp_collectors")]
    barh(a, names, vals, "{:.1f}")
    label(a, f"Pressure drop: {b['dp'] / 1000:.0f} kPa, pump {b['pump_W']:.0f} W", "kPa")
    a = ax[1, 1]
    items = design.costs(cfg, b)
    barh(a, list(items), [v / 1e6 for v in items.values()], "{:.2f}")
    label(a, f"Investment: {b['capex'] / 1e6:.1f} million EGP (most prices assumed)", "million EGP")
    return fig


def barh(a, names, vals, fmt):
    a.barh(names, vals, color=BLUE, height=0.62)
    a.invert_yaxis()
    a.grid(False)
    for i, v in enumerate(vals):
        a.text(v, i, " " + fmt.format(v), va="center", fontsize=8.5, color=INK)
    a.margins(x=0.14)


def alternatives(cfg, result):
    """Best field for each number of collectors in series."""
    rows = [r for r in result["table"] if r["feasible"] and r["label"].startswith("best with")]
    fig, ax = new(2, 3, (12, 6.4), f"Series-parallel alternatives ({case_text(cfg)})")
    x = [f"{r['series']:.0f}×{r['parallel']:.0f}" for r in rows]
    best = result["best"]["series"]
    for a, (key, f, title, unit) in zip(ax.flat, [
            ("collectors", 1, "Collector count", ""), ("land_m2", 1, "Land area", "m²"),
            ("pump_W", 1, "Pumping power", "W"), ("capex", 1e-6, "Investment", "million EGP"),
            ("flow_Lh", 1, "Flow per collector", "L/h"), ("cost_year", 1e-3, "Annual cost (minimized)", "1000 EGP")]):
        v = [r[key] * f for r in rows]
        a.bar(x, v, color=[ORANGE if r["series"] == best else BLUE for r in rows], width=0.7)
        label(a, title, "series × parallel strings", unit)
        a.tick_params(axis="x", rotation=60)
        lo, hi = min(v), max(v)
        a.set_ylim(0, hi * 1.12)
        for i, r in enumerate(rows):
            if r["series"] == best:
                a.text(i, v[i], f"{v[i]:.3g}" if v[i] < 100 else f"{v[i]:.0f}", ha="center", va="bottom", fontsize=9)
    fig.text(0.99, 0.985, "orange = selected", ha="right", va="top", fontsize=9, color=MUTED)
    return fig


def tilt_spacing(cfg, b):
    """Why this tilt, azimuth and row spacing: effect of each on irradiation, shading, count and land."""
    fig, ax = new(2, 3, (12.5, 7), f"Tilt, azimuth and row spacing ({case_text(cfg)})")
    n, s = b["series"], b["per_row"]
    tilts = np.arange(5, 66, 1.0)
    p = cfg["process"]
    use = design.window(p["operating_start_h"], p["operating_end_h"])

    def yearly(tilt, az, pitch):
        """Annual in-plane irradiation and the part of it lost by row shading, kWh/m2 in operating hours."""
        total, lost = 0, 0
        for m in range(1, 13):
            r = solar.tilted(cfg, solar.hourly_sky(cfg, m), tilt, az, pitch)
            total = total + r["G"][..., use].sum(-1) * solar.MONTH_DAYS[m - 1] / 1000
            lost = lost + (r["beam"] * r["shade"])[..., use].sum(-1) * solar.MONTH_DAYS[m - 1] / 1000
        return total, lost

    a = ax[0, 0]
    H, _ = yearly(tilts, np.zeros_like(tilts), np.full_like(tilts, 100.0))
    a.plot(tilts, H, color=BLUE, lw=2)
    i = np.argmax(H)
    a.plot(tilts[i], H[i], "o", color=BLUE, ms=7)
    a.annotate(f"max at {tilts[i]:.0f}°", (tilts[i], H[i]), (0, 7), textcoords="offset points", ha="center", fontsize=9)
    a.margins(y=0.15)
    label(a, "Annual irradiation, no shading", "tilt (°)", "kWh/m²")
    a = ax[0, 1]
    d = design.size(cfg, tilts, np.full_like(tilts, b["azimuth"]), n, s)
    ok = ~(d["too_cold"] | d["too_hot"])
    curve(a, tilts, np.where(ok, d["collectors"], np.nan), b["tilt"], b["collectors"])
    label(a, "Collectors needed", "tilt (°)")
    a = ax[0, 2]
    curve(a, tilts, np.where(ok, d["land_m2"], np.nan), b["tilt"], b["land_m2"])
    label(a, "Land area", "tilt (°)", "m²")
    a = ax[1, 0]
    az = np.arange(-60, 61, 10.0)
    d = design.size(cfg, np.full_like(az, b["tilt"]), az, n, s)
    ok = ~(d["too_cold"] | d["too_hot"])
    curve(a, az, np.where(ok, d["collectors"], np.nan), b["azimuth"], b["collectors"])
    label(a, "Collectors needed", "azimuth (°, east − / west +)")
    P = np.linspace(cfg["collector"]["length_m"] * solar.cos(b["tilt"]) + 0.2, 1.6 * b["pitch"], 40)
    H, lost = yearly(np.full_like(P, b["tilt"]), np.full_like(P, b["azimuth"]), P)
    a = ax[1, 1]
    curve(a, P, 100 * lost / H, b["pitch"], np.interp(b["pitch"], P, 100 * lost / H), "{:.2f} %")
    label(a, "Irradiation lost by shading", "row spacing D (m)", "%")
    a.set_ylim(0, None)
    a = ax[1, 2]
    land = design.geometry(cfg, n, s, b["rows"], b["tilt"], b["azimuth"], P)["land_m2"]
    curve(a, P, land, b["pitch"], b["land_m2"])
    label(a, "Land area", "row spacing D (m)", "m²")
    fig.text(0.99, 0.985, "orange = selected", ha="right", va="top", fontsize=9, color=MUTED)
    return fig


def curve(a, x, y, x0, y0, fmt="{:.0f}"):
    a.plot(x, y, color=BLUE, lw=2)
    a.plot(x0, y0, "o", color=ORANGE, ms=8, mec="white", mew=1.5, zorder=5)
    a.annotate(fmt.format(y0), (x0, y0), (0, 9), textcoords="offset points", ha="center", fontsize=9)
    a.margins(y=0.18)


def daily(cfg, field):
    """Summer and winter daily profiles of a fixed field, with the unmet demand shaded."""
    f = cfg["fixed_field"]
    months = [int(f["summer_month"]), int(f["winter_month"])]
    fig, ax = new(5, 2, (11, 12), f"Fixed field of {field['collectors']:.0f} collectors "
                  f"({field['series']:.0f} × {field['parallel']:.0f}), {cfg['site']['city']}, "
                  f"{f['control']}-flow pump")
    for j, m in enumerate(months):
        d = simulate.day(cfg, field, m)
        h = d["hour"]
        name = f"{'Summer' if j == 0 else 'Winter'} ({config.MONTHS[m - 1]})"
        a = ax[0, j]
        a.plot(h, d["G"], color=ORANGE, lw=2)
        label(a, f"{name}: irradiance on the collector plane", "", "W/m²")
        a = ax[1, j]
        a.plot(h, d["t_amb"], color=BLUE, lw=2)
        label(a, "Ambient temperature", "", "°C")
        a = ax[2, j]
        a.bar(h, d["used"], width=0.86, color=BLUE, label="solar heat used")
        a.bar(h, d["unmet"], width=0.86, bottom=d["used"], color="white", ec=ORANGE, hatch="////", lw=0.8,
              label="unmet demand")
        a.bar(h, d["surplus"], width=0.86, bottom=d["demand"], color=DARK, label="surplus")
        a.legend(frameon=False, fontsize=8, loc="upper left")
        label(a, f"Heat output: unmet {d['unmet'].sum():.0f} of {d['demand'].sum():.0f} kWh/day", "", "kW")
        a = ax[3, j]
        a.plot(h, d["t_out"], "o-", color=ORANGE, lw=2, ms=5)
        a.axhline(cfg["process"]["outlet_C"], color=MUTED, lw=1, ls="--")
        a.text(1, cfg["process"]["outlet_C"], "target", fontsize=8.5, color=MUTED, va="bottom")
        label(a, "Outlet temperature (cooler off)", "", "°C")
        a = ax[4, j]
        a.plot(h, 100 * d["eta"], "o-", color=BLUE, lw=2, ms=5)
        label(a, "Field efficiency (heat delivered / tilted irradiation)", "standard time (h)", "%")
    for row in ax:
        lo = min(a.get_ylim()[0] for a in row)
        hi = max(a.get_ylim()[1] for a in row)
        for a in row:
            a.set_ylim(lo, hi * 1.05)
            a.set_xlim(0, 24)
            a.set_xticks(range(0, 25, 3))
    top = ax[2, 0].get_ylim()[1]
    for a in ax[2]:
        a.set_ylim(0, top * 1.3)
    return fig


def yearly(cfg, field, y):
    """Month-by-month energy balance of a fixed field."""
    fig, ax = new(1, 2, (12, 4.2), f"Fixed field through the year ({cfg['site']['city']}, "
                  f"{field['collectors']:.0f} collectors): solar covers {100 * y['total']['solar_fraction']:.0f} % "
                  "of the demand")
    x = config.MONTHS
    get = lambda k: np.array([r[k] for r in y["months"]]) / 1000
    a = ax[0, 0]
    a.bar(x, get("used"), color=BLUE, width=0.75, label="used")
    a.bar(x, get("unmet"), bottom=get("used"), color="white", ec=ORANGE, hatch="////", lw=0.8, width=0.75, label="unmet")
    a.bar(x, get("surplus"), bottom=get("demand"), color=DARK, width=0.75, label="surplus")
    a.set_ylim(0, 1.25 * (get("demand") + get("surplus")).max())
    a.legend(frameon=False, ncol=3, fontsize=9, loc="upper left")
    label(a, "Heat", "", "MWh/month")
    a = ax[0, 1]
    a.plot(x, 100 * (get("used") + get("surplus")) / get("irradiation"), "o-", color=BLUE, lw=2, ms=6)
    a.set_ylim(0, None)
    label(a, "Monthly field efficiency", "", "%")
    return fig


PANELS = [("collectors", 1, "Collector count", ""), ("arrangement", 1, "Arrangement", "collectors in series"),
          ("land_m2", 1, "Land area", "m²"), ("pump_W", 1, "Pumping power", "W"),
          ("capex", 1e-6, "Investment", "million EGP"), ("eta_field", 100, "Field efficiency", "%")]


def parameter(cfg, name, title, records):
    """Effect of one input on the redesigned field (records from parametric.vary)."""
    fig, ax = new(2, 3, (12, 6.2), f"Effect of {title}   (base case: {case_text(cfg)})")
    x = [r["value"] for r in records]
    text = any(isinstance(v, str) for v in x)
    pos = np.arange(len(x)) if text else np.array(x, float)
    base = config.parse(str(cfg[name.split(".")[0]][name.split(".")[1]]))
    for a, (key, f, head, unit) in zip(ax.flat, PANELS):
        k = "series" if key == "arrangement" else key
        y = np.array([r[k] * f if r["feasible"] else np.nan for r in records])
        if text:
            a.bar(pos, y, color=BLUE, width=0.55)
        else:
            a.plot(pos, y, "o-", color=BLUE, lw=2, ms=6)
        for i, (xi, yi, r) in enumerate(zip(pos, y, records)):
            if r["feasible"] and r["value"] == base:
                a.plot(xi, yi, "o", color=ORANGE, ms=8, zorder=5)
            if key == "arrangement" and r["feasible"]:
                near = y[max(i - 1, 0):i + 2]                    # on a steep line the label moves sideways, off the line
                up, slope = i % 2 == 0 or text, 0 if text or i == 0 else np.sign(near[-1] - near[0]) if np.isfinite(near).all() else 0
                a.annotate(f"{r['series']:.0f}×{r['parallel']:.0f}", (xi, yi), (-10 * slope * (1 if up else -1), 8 if up else -15),
                           textcoords="offset points", ha="center", fontsize=8.5)
            if not r["feasible"]:
                a.annotate("no feasible design", (xi, 0.03), xycoords=("data", "axes fraction"), ha="center", va="bottom",
                           rotation=90, fontsize=7.5, color=MUTED)
        label(a, head + (" (series × parallel)" if key == "arrangement" else ""), title, unit)
        a.set_xticks(pos, [v if isinstance(v, str) else f"{v / 1000:g}k" if v >= 10000 else f"{v:g}" for v in x])
        if key == "arrangement":
            a.yaxis.get_major_locator().set_params(integer=True)
        good = y[np.isfinite(y)]
        if len(good):
            a.set_ylim(0, good.max() * (1.35 if key == "arrangement" else 1.2))
        if not text:
            edge = (0.14 if key == "arrangement" else 0.08) * (pos[-1] - pos[0])
            a.set_xlim(pos[0] - edge, pos[-1] + edge)            # also shows the values without a feasible design
    fig.text(0.99, 0.985, "orange = base case", ha="right", va="top", fontsize=9, color=MUTED)
    return fig


def city_month(cfg, data):
    """All 12 months in several cities; data[city] = 12 records."""
    fig, ax = new(2, 3, (12.5, 6.6), "Field redesigned for every month and city "
                  f"({cfg['process']['heat_load_kW']:g} kW, {cfg['process']['feed_inlet_C']:g} to "
                  f"{cfg['process']['outlet_C']:g} °C)")
    x = np.arange(12)
    for a, (key, f, head, unit) in zip(ax.flat, PANELS):
        k = "series" if key == "arrangement" else key
        for color, mark, (city, recs) in zip((BLUE, ORANGE, DARK, "#6a4ce2", "#b0208a", "#ec4647"), "osD^vP", data.items()):
            y = [r[k] * f if r["feasible"] else np.nan for r in recs]
            a.plot(x, y, marker=mark, color=color, lw=2, ms=5, label=city)
        a.set_xticks(x, [m[0] for m in config.MONTHS])
        a.set_ylim(0, a.get_ylim()[1] * 1.05)
        label(a, "Collectors in series" if key == "arrangement" else head, "", "" if key == "arrangement" else unit)
    fig.legend(*ax[0, 0].get_legend_handles_labels(), loc="outside upper right", ncol=6, frameon=False, fontsize=9.5)
    missing = [f"{c} {config.MONTHS[i]}" for c, rs in data.items() for i, r in enumerate(rs) if not r["feasible"]]
    if missing:
        fig.text(0.01, -0.02, "Gaps = no feasible design on the available land: " + ", ".join(missing), fontsize=9, color=MUTED)
    return fig


def tornado(cfg, change, rows):
    """One-at-a-time sensitivity; rows = [(name, low record, high record)], base in rows[0][3]."""
    base = rows[0][3]
    fig, ax = new(1, 4, (13, 4), f"Sensitivity: every input changed by ±{100 * change:.0f} %")
    for j, (a, (key, head)) in enumerate(zip(ax.flat, [("collectors", "Collector count"), ("land_m2", "Land area"),
                                                       ("pump_W", "Pumping power"), ("capex", "Investment")])):
        for i, (name, low, high, _) in enumerate(rows):
            for rec, color, shift in ((low, BLUE, -0.19), (high, ORANGE, 0.19)):
                if rec["feasible"]:
                    v = 100 * (rec[key] / base[key] - 1)
                    a.barh(i + shift, v, height=0.36, color=color)
                else:
                    a.text(0, i + shift, " no design", fontsize=7.5, va="center", color=MUTED)
        a.axvline(0, color=INK, lw=1)
        a.set_yticks(range(len(rows)), [r[0] for r in rows] if j == 0 else [""] * len(rows))
        a.invert_yaxis()
        a.grid(False)
        a.grid(axis="x", color=GRID, lw=0.8)
        label(a, head, "change (%)")
    handles = [Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE)]
    fig.legend(handles, [f"input −{100 * change:.0f} %", f"input +{100 * change:.0f} %"], loc="outside upper right",
               ncol=2, frameon=False, fontsize=9)
    return fig


def combined(cfg, xname, xs, yname, ys, recs):
    """Two inputs changed together: 2-D maps with the value in every cell."""
    from matplotlib.colors import LinearSegmentedColormap
    fig, ax = new(2, 2, (12.5, 8), f"Combined study: {xname} and {yname}")
    cmap = LinearSegmentedColormap.from_list("blues", BLUES)
    for a, (key, f, head, fmt) in zip(ax.flat, [
            ("collectors", 1, "Collector count (series × parallel)", "{:.0f}"), ("land_m2", 1, "Land area (m²)", "{:.0f}"),
            ("pump_W", 1, "Pumping power (W)", "{:.0f}"), ("capex", 1e-6, "Investment (million EGP)", "{:.1f}")]):
        Z = np.array([[r[key] * f if r["feasible"] else np.nan for r in row] for row in recs])
        a.imshow(Z, origin="lower", cmap=cmap, aspect="auto")
        mid = np.nanmin(Z) + 0.55 * (np.nanmax(Z) - np.nanmin(Z))
        for i, row in enumerate(recs):
            for j, r in enumerate(row):
                t = "–" if not r["feasible"] else fmt.format(Z[i, j]) + (
                    f"\n{r['series']:.0f}×{r['parallel']:.0f}" if key == "collectors" else "")
                a.text(j, i, t, ha="center", va="center", fontsize=8.5,
                       color="white" if r["feasible"] and Z[i, j] > mid else INK)
        a.grid(False)
        a.set_xticks(range(len(xs)), [f"{v:g}" for v in xs])
        a.set_yticks(range(len(ys)), [f"{v:g}" for v in ys])
        label(a, head, xname, yname)
    fig.text(0.99, 0.985, "– = no feasible design", ha="right", va="top", fontsize=9, color=MUTED)
    return fig
