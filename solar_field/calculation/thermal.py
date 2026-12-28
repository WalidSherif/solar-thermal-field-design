"""Collector efficiency, series strings and fluid properties."""
import numpy as np

# Saturated water, 0-100 C (standard steam-table values)
_T = np.arange(0, 101, 10)
_RHO = [999.8, 999.7, 998.2, 995.7, 992.2, 988.0, 983.2, 977.8, 971.8, 965.3, 958.4]
_CP = [4217, 4192, 4182, 4178, 4179, 4181, 4185, 4190, 4197, 4205, 4216]
_MU = np.array([1.792, 1.307, 1.002, 0.798, 0.653, 0.547, 0.467, 0.404, 0.355, 0.315, 0.282]) * 1e-3


def fluid(cfg, T):
    """Density [kg/m3], specific heat [J/kg K], viscosity [Pa s] at temperature T."""
    f = cfg["fluid"]
    if f["type"] == "water":
        return np.interp(T, _T, _RHO), np.interp(T, _T, _CP), np.interp(T, _T, _MU)
    return f["density"], f["cp"], f["viscosity"]


def loop(cfg):
    """Water temperatures of the collector loop at the plant: (to the field, from the field).

    The heat exchanger has equal flows on both sides, so the loop is hotter than the process water by the
    same difference at both ends. This difference is kept at all hours (at part load the real one is smaller).
    """
    p = cfg["process"]
    return p["feed_inlet_C"] + p["exchanger_approach_K"], p["outlet_C"] + p["exchanger_approach_K"]


def before_pipe(T_end, Ta, UA, C):
    """Water temperature at the start of a pipe that gives T_end at its other end [C]. C = flow x cp [W/K].

    The pipe loses UA (T_start - Ta), so T_end = T_start - UA (T_start - Ta) / C, solved for T_start.
    """
    return Ta + (T_end - Ta) / (1 - np.minimum(UA / C, 0.9))


def efficiency(cfg, G, Tm, Ta):
    """EN ISO 9806 curve: eta = eta0 - a1 (Tm-Ta)/G - a2 (Tm-Ta)^2/G."""
    c, x = cfg["collector"], np.asarray(Tm, float) - Ta
    return c["eta0"] - c["a1"] * x / G - c["a2"] * x ** 2 / G


def stage(cfg, T_in, S, Ta, m_cp):
    """Outlet temperature of ONE collector.

    Energy balance  m cp (To - Ti) = A [eta0 S - a1 (Tm - Ta) - a2 (Tm - Ta)^2],  Tm = (Ti + To)/2.
    With x = Tm - Ti this is a quadratic, so no iteration is needed.
    """
    c, A = cfg["collector"], cfg["collector"]["area_m2"]
    d = T_in - Ta
    qa = A * c["a2"]
    qb = 2 * m_cp + A * c["a1"] + 2 * A * c["a2"] * d
    qc = A * (c["eta0"] * S - c["a1"] * d - c["a2"] * d ** 2)
    x = 2 * qc / (qb + np.sqrt(np.maximum(qb ** 2 + 4 * qa * qc, 0)))
    return T_in + 2 * x


def string_outlet(cfg, T_in, S, Ta, m_cp, series):
    """March through a string: the outlet of collector k is the inlet of collector k+1."""
    T = np.broadcast_to(np.asarray(T_in, float), np.broadcast(T_in, S, m_cp, series).shape).copy()
    for k in range(int(np.max(series))):
        T = np.where(k < series, stage(cfg, T, S, Ta, m_cp), T)
    return T


def string_profile(cfg, T_in, S, Ta, m_cp, series):
    """Temperatures at the inlet and after each collector of one string."""
    T = [float(T_in)]
    for _ in range(int(series)):
        T.append(float(stage(cfg, T[-1], S, Ta, m_cp)))
    return np.array(T)


def flow_for_outlet(cfg, T_in, T_out, S, Ta, series, m_low, m_high, cp):
    """String flow [kg/s] that gives exactly T_out, limited to the range m_low ... m_high.

    Returns flow and two flags: too_cold (T_out not reached even at minimum flow) and
    too_hot (even maximum flow is hotter than T_out).

    a2 = 0: exact formula. With T* = Ta + eta0 S / a1 (stagnation) and p = A a1 / (2 m cp) every collector
            reduces the distance to T* by the factor (1 - p)/(1 + p), so after N collectors
            (T* - Tout)/(T* - Tin) = [(1 - p)/(1 + p)]^N, which is solved for p and then m.
    a2 > 0: false-position search (Illinois method) in u = 1/m, because the outlet temperature is almost linear in u.
    """
    c = cfg["collector"]
    if c["a2"] == 0 and c["a1"] > 1e-6:
        T_star = Ta + c["eta0"] * S / c["a1"]
        reach = (T_star > T_out) & (T_star > T_in)
        ratio = np.where(reach, (T_star - T_out) / np.where(reach, T_star - T_in, 1), 0)
        r = ratio ** (1 / np.asarray(series, float))
        m = np.where(reach, c["area_m2"] * c["a1"] / (2 * cp) * (1 + r) / np.maximum(1 - r, 1e-12), 0)
        return np.clip(m, m_low, m_high), m < m_low, m > m_high
    shape = np.broadcast(T_in, T_out, S, series).shape
    error = lambda u: string_outlet(cfg, T_in, S, Ta, cp / u, series) - T_out
    ua, ub = np.full(shape, 1 / m_high), np.full(shape, 1 / m_low)           # coldest and hottest outlet
    ea, eb = error(ua), error(ub)
    too_cold, too_hot = eb < 0, ea > 0
    solve = ~(too_cold | too_hot)
    u = np.where(too_cold, ub, ua)
    side = np.zeros(shape)                                                   # which end moved last
    for _ in range(10):
        gap = np.where(eb - ea > 1e-12, eb - ea, 1)
        u = np.where(solve & (eb - ea > 1e-12), ua - ea * (ub - ua) / gap, u)
        e = error(u)
        hot = e > 0
        ea, eb = (np.where(hot, np.where(side > 0, ea / 2, ea), e), np.where(hot, e, np.where(side < 0, eb / 2, eb)))
        ua, ub, side = np.where(hot, ua, u), np.where(hot, u, ub), np.where(hot, 1, -1)
    return 1 / u, too_cold, too_hot
