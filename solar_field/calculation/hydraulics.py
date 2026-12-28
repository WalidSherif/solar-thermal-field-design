"""Pressure drop, pipe sizes, pumping power and pipe heat loss.

Pipe network (reverse return, so every string has the same path length):

    plant -> pump -> cold main -> cold header (west side, south to north) -> row pipe -> string
    string -> row pipe -> hot header (east side, south to north) -> hot main -> plant
"""
import numpy as np

from .. import config
from .thermal import fluid, loop


def friction_factor(Re, rel_rough):
    """Darcy f: 64/Re laminar, Swamee-Jain turbulent, straight line between Re 2300 and 4000."""
    Re = np.maximum(Re, 1.0)
    turb = lambda r: 0.25 / np.log10(rel_rough / 3.7 + 5.74 / r ** 0.9) ** 2
    mix = np.clip((Re - 2300) / 1700, 0, 1)
    return np.where(Re < 2300, 64 / Re, (1 - mix) * 64 / 2300 + mix * turb(np.maximum(Re, 4000)))


def friction(V, D, L, rho, mu, rough):
    """Darcy-Weisbach pressure drop [Pa] of flow V [m3/s] and the velocity [m/s]."""
    v = 4 * V / (np.pi * D ** 2)
    return friction_factor(rho * v * D / mu, rough / D) * L / D * rho * v ** 2 / 2, v


def manifold_factor(n):
    """Christiansen factor: friction of a header that loses its flow through n equal branches."""
    n = np.maximum(n, 1)
    return 1 / 3 + 1 / (2 * n) + 1 / (6 * n ** 2)


def reverse_return(n):
    """Friction of the longest path through a supply and a return header with n equal branches.

    Each part of a header carries a whole number of branch flows. The path through branch k passes the supply
    parts with n-1, n-2, ... n-k flows and the return parts with k+1, ... n-1 flows. Friction rises with
    flow^2, so the sum of the squares is returned, in units of (one branch flow, one branch spacing).
    The largest sum belongs to the middle branch.
    """
    squares = lambda x: x * (x + 1) * (2 * x + 1) / 6                        # 1 + 4 + 9 + ... + x^2
    n = np.asarray(n, float)
    k = np.floor((n - 1) / 2)
    return 2 * squares(n - 1) - squares(k) - squares(n - 1 - k)


def natural_flows(cfg, n, V, DN, spacing, linear, square):
    """Flow of n equal branches between two reverse-return headers when no valve is adjusted (1 = mean flow).

    V: mean branch flow [m3/s]. Pressure drop [Pa] of a branch with x times this flow: linear x + square x^2.
    The branch flows are changed until every path has the same pressure drop.
    """
    table = config.pipes()
    rho, _, mu = fluid(cfg, sum(loop(cfg)) / 2)
    D, rough = table["inner_mm"][list(table["DN"]).index(DN)] / 1000, cfg["piping"]["roughness_mm"] / 1000
    x = np.ones(n)
    for _ in range(200):
        supply, ret = x[::-1].cumsum()[::-1][1:], x.cumsum()[:-1]             # flow of each header part
        ds, dr = (friction(q * V, D, spacing, rho, mu, rough)[0] for q in (supply, ret))
        header = np.r_[0, ds.cumsum()] + np.r_[dr[::-1].cumsum()[::-1], 0]
        left = np.maximum((header + linear * x + square * x ** 2).mean() - header, 1.0)     # for the branch itself
        new = (np.sqrt(linear ** 2 + 4 * square * left) - linear) / (2 * square)
        x = 0.7 * x + 0.3 * new * n / new.sum()
    return x


MAX_PUMPS = 8


def pumps_needed(cfg, V, dp, rho):
    """Pumps in parallel [-] so that the field gets its highest flow (V [m3/s] and dp [Pa] at design flow).

    MAX_PUMPS + 1 means that even MAX_PUMPS pumps are too small: pump_warning reports it.
    """
    p, r = cfg["pump"], cfg["pump"]["max_speed_ratio"]
    flow, head = V * 3600 * r, dp / (rho * 9.81) * r ** 2
    need = np.full(np.shape(flow), MAX_PUMPS + 1.0)
    for n in range(MAX_PUMPS, 0, -1):
        need = np.where(np.interp(flow / n, p["curve_flow_m3h"], p["curve_head_m"], right=0) >= head, n, need)
    return need


def pump_warning(cfg, V, dp, rho):
    """The pump of the input file can be too small for the field: say so."""
    if pumps_needed(cfg, V, dp, rho) <= MAX_PUMPS:
        return []
    r = cfg["pump"]["max_speed_ratio"]
    return [f"The pump {cfg['pump']['name']} is too small: the field needs {float(dp) / (rho * 9.81) * r ** 2:.1f} m at "
            f"{float(V) * 3600 * r:.1f} m3/h. Enter the curve of a larger pump"]


def collector_dp(cfg, m, T):
    """Pressure drop [Pa] of one collector at flow m [kg/s]."""
    c = cfg["collector"]
    rho, _, mu = fluid(cfg, T)
    V = m / rho
    if c["pressure_drop_model"] == "coefficients":
        Lh = V * 3.6e6
        return c["dp_k1"] * Lh + c["dp_k2"] * Lh ** 2
    n, d, D = c["riser_count"], c["riser_inner_mm"] / 1000, c["manifold_inner_mm"] / 1000
    risers, v = friction(V / n, d, c["length_m"], rho, mu, 1.5e-6)         # smooth copper tubes
    risers = risers + 1.5 * rho * v ** 2 / 2                               # riser entry 0.5 + exit 1.0
    manifold, u = friction(V, D, 2 * c["width_m"], rho, mu, 1.5e-6)
    # manifolds feed the risers one after another; K = 2 for the coupling and turns between collectors
    return risers + manifold * manifold_factor(n) + 2.0 * rho * u ** 2 / 2


def pick_pipe(cfg, V):
    """Index of the smallest standard pipe that keeps the velocity below the limit."""
    p, table = cfg["piping"], config.pipes()
    need = np.sqrt(4 * np.asarray(V) / (np.pi * p["max_velocity_ms"])) * 1000
    i = np.maximum(np.searchsorted(table["inner_mm"], need), np.searchsorted(table["DN"], p["min_DN"]))
    return np.minimum(i, len(table["DN"]) - 1)


def loss_per_metre(cfg, i):
    """Heat loss coefficient [W/m K] of insulated pipe i: insulation + outside film."""
    p, table = cfg["piping"], config.pipes()
    r1 = table["outer_mm"][i] / 2000
    r2 = r1 + np.maximum(p["insulation_mm"], p["insulation_per_diameter"] * table["inner_mm"][i]) / 1000
    return 1 / (np.log(r2 / r1) / (2 * np.pi * p["insulation_k"]) + 1 / (2 * np.pi * r2 * p["outside_h"]))


def row_width(cfg, per_row, string_width):
    """Length of a row [m]: there is no gap after its last collector."""
    return per_row * string_width - cfg["land"]["gap_between_collectors_m"] - cfg["land"]["gap_between_strings_m"]


def network(cfg, m_string, series, per_row, rows, pitch, string_width, T_cold, T_hot, sizes=None,
            m_design=None):
    """Pipe sizes, pressure drop, pumping power, heat loss coefficient and pipe price of a whole field.

    sizes: pipes already installed (from an earlier call). Without it the pipes are chosen for this flow.
    m_design: string flow for which the losses of the heat exchanger and the balancing valve are given.
    """
    p, table = cfg["piping"], config.pipes()
    T_mean = (T_cold + T_hot) / 2
    rho, _, mu = fluid(cfg, T_mean)
    rough = p["roughness_mm"] / 1000
    strings = per_row * rows
    V_string, V_row, V_total = m_string / rho, m_string * per_row / rho, m_string * strings / rho
    V_along = m_string * np.maximum(per_row - 1, 1) / rho                  # flow entering the pipe along a row

    if sizes is None:
        sizes = tuple(pick_pipe(cfg, V) for V in (V_total, V_row, V_along, V_string))
    main, row, along, conn = sizes
    header_len = (rows - 1) * pitch
    along_len = (per_row - 1) * string_width
    stub = cfg["land"]["header_space_m"]                                   # header to row, each side [m]
    width = row_width(cfg, per_row, string_width)
    cold_main, hot_main = p["plant_distance_m"], p["plant_distance_m"] + 2 * stub + width + header_len

    def line(V, i, L, factor=1.0, K=0.0):
        dp, v = friction(V, table["inner_mm"][i] / 1000, L, rho, mu, rough)
        return dp * factor + K * rho * v ** 2 / 2

    dp_main = line(V_total, main, cold_main + hot_main,
                   K=p["main_elbows"] * p["K_elbow"] + p["K_check_valve"] + p["K_strainer"] + 4 * p["K_ball_valve"])
    dp_header = line(V_total, main, pitch, reverse_return(rows) / rows ** 2)
    dp_row = line(V_row, row, 2 * stub, K=2 * p["K_tee_branch"] + 2 * p["K_ball_valve"])
    dp_along = np.where(per_row > 1, line(V_along, along, string_width, reverse_return(per_row) / np.maximum(per_row - 1, 1) ** 2), 0)
    dp_conn = line(V_string, conn, 2.0,
                   K=2 * p["K_tee_branch"] + 2 * p["K_ball_valve"] + p["string_elbows"] * p["K_elbow"])
    dp_coll = series * collector_dp(cfg, m_string, T_mean)
    fixed = (p["heat_exchanger_kPa"] + p["balancing_valve_kPa"]) * 1000 * np.ones_like(dp_coll)
    if m_design is not None:
        fixed = fixed * (m_string / m_design) ** 2
    dp = dp_main + dp_header + dp_row + dp_along + dp_conn + dp_coll + fixed

    price = lambda i: table["price_per_m"][i]
    u = lambda i: loss_per_metre(cfg, i)
    side = lambda f: f(main) * header_len + f(row) * stub * rows + f(along) * along_len * rows + f(conn) * strings
    return dict(
        sizes=sizes, dp=dp, dp_main=dp_main, dp_header=dp_header, dp_row=dp_row + dp_along, dp_connection=dp_conn,
        dp_collectors=dp_coll, dp_fixed=fixed, v_main=4 * V_total / (np.pi * (table["inner_mm"][main] / 1000) ** 2),
        pump_W=dp * V_total / (cfg["pump"]["pump_efficiency"] * cfg["pump"]["motor_efficiency"]),
        UA_cold=side(u) + u(main) * cold_main, UA_hot=side(u) + u(main) * hot_main,
        pipe_price=2 * side(price) + price(main) * (cold_main + hot_main),
        pipe_length=2 * (header_len + rows * (stub + along_len) + strings) + cold_main + hot_main,
        DN_main=table["DN"][main], DN_row=table["DN"][row], DN_along=table["DN"][along], DN_string=table["DN"][conn])
