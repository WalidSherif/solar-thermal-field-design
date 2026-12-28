"""Solar geometry, tilted-plane irradiance and row shading (Duffie & Beckman, chapters 1 and 2).

All angles in degrees. Azimuth 0 = south, west positive. Every function accepts numbers or numpy arrays.
"""
import numpy as np

from .. import config

MEAN_DAY = [17, 47, 75, 105, 135, 162, 198, 228, 258, 288, 318, 344]   # Klein's average day of each month
MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
sin = lambda a: np.sin(np.radians(a))
cos = lambda a: np.cos(np.radians(a))


def declination(n):
    return 23.45 * sin(360 * (284 + n) / 365)


def equation_of_time(n):
    """Minutes (Duffie & Beckman eq. 1.5.3)."""
    B = 360 * (n - 1) / 365
    return 229.2 * (0.000075 + 0.001868 * cos(B) - 0.032077 * sin(B) - 0.014615 * cos(2 * B) - 0.04089 * sin(2 * B))


def sun_position(lat, n, solar_hour):
    """Solar altitude and azimuth."""
    d, w = declination(n), 15 * (np.asarray(solar_hour, float) - 12)
    s = sin(lat) * sin(d) + cos(lat) * cos(d) * cos(w)
    altitude = np.degrees(np.arcsin(np.clip(s, -1, 1)))
    azimuth = np.degrees(np.arctan2(cos(d) * sin(w), sin(lat) * cos(d) * cos(w) - cos(lat) * sin(d)))
    return altitude, azimuth


def cos_incidence(altitude, azimuth, tilt, surface_azimuth):
    """cos(theta) = cos(z)cos(b) + sin(z)sin(b)cos(gs-g); zero when the sun is behind the plane."""
    return np.maximum(0, sin(altitude) * cos(tilt) + cos(altitude) * sin(tilt) * cos(azimuth - surface_azimuth))


def clear_sky(n, altitude):
    """Clear-sky model: beam normal I_B = A exp(-k m), diffuse horizontal = C I_B."""
    A = 1160 + 75 * sin(360 * (n - 275) / 365)
    k = 0.174 + 0.035 * sin(360 * (n - 100) / 365)
    C = 0.095 + 0.04 * sin(360 * (n - 100) / 365)
    s = sin(altitude)
    beam = np.where(s > 0.01, A * np.exp(-k / np.maximum(s, 0.01)), 0.0)
    return beam, C * beam


def hourly_sky(cfg, month):
    """24 hourly values of the mean day: beam normal, diffuse, global, ambient temperature, sun position."""
    site, w = cfg["site"], config.weather(cfg["site"]["city"])
    m = int(month) - 1
    n = MEAN_DAY[m]
    clock = np.arange(24) + 0.5                            # middle of each hourly mean
    if site["irradiance_model"] == "nasa":
        # NASA 'local solar time' = UTC + round(lon/15) h: correct the rest to true solar time
        solar = clock + (4 * (w["lon"] - 15 * round(w["lon"] / 15)) + equation_of_time(n)) / 60
        alt, az = sun_position(w["lat"], n, solar)
        beam, diffuse, ghi = w["DNI"][m].copy(), w["DHI"][m].copy(), w["GHI"][m].copy()
        beam[alt <= 0] = 0
    else:
        solar = clock
        alt, az = sun_position(w["lat"], n, solar)
        beam, diffuse = clear_sky(n, alt)
        ghi = beam * np.maximum(sin(alt), 0) + diffuse
    f = site["irradiance_factor"]
    t_amb = w["T_amb"][m] if site["ambient_temperature_C"] == "auto" else np.full(24, site["ambient_temperature_C"])
    return dict(hour=clock, solar=solar, altitude=alt, azimuth=az, beam=beam * f, diffuse=diffuse * f,
                ghi=ghi * f, t_amb=np.asarray(t_amb, float))


def iam(cfg, theta):
    """Incidence angle modifier from the certificate table."""
    table = cfg["collector"]["iam"]
    return np.interp(theta, np.linspace(0, 90, len(table)), table)


def shaded_fraction(altitude, azimuth, tilt, surface_azimuth, pitch, length):
    """Part of the slope length that the row in front shades (long rows, similar triangles)."""
    alt = np.maximum(altitude, 0.1)
    depth = length * (cos(tilt) + sin(tilt) * cos(azimuth - surface_azimuth) * cos(alt) / sin(alt))
    return np.where(altitude > 0, np.clip(1 - pitch / np.maximum(depth, 1e-6), 0, 1), 0)


def tilted(cfg, sky, tilt, surface_azimuth, pitch):
    """Irradiance on the collector plane for each hour (last axis = 24 h).

    G         total irradiance in the plane, unshaded (I_BC + I_DC + I_RC)
    S         irradiance after incidence-angle and dust losses (eta0 * S is what is absorbed)
    S_shaded  the same for a row that has another row in front of it
    """
    tilt, g, pitch = (np.asarray(x, float)[..., None] for x in (tilt, surface_azimuth, pitch))
    alt, az = sky["altitude"], sky["azimuth"]
    ct = cos_incidence(alt, az, tilt, g)
    beam = sky["beam"] * ct
    diffuse = sky["diffuse"] * (1 + cos(tilt)) / 2                          # isotropic sky
    ground = cfg["site"]["albedo"] * sky["ghi"] * (1 - cos(tilt)) / 2
    k_sky = k_ground = cfg["collector"]["diffuse_iam"]                      # Kd of the certificate
    if k_sky == "auto":       # equivalent angles for sky and ground radiation: Brandemuehl & Beckman (D&B eq. 5.4.1-2)
        k_sky = iam(cfg, 59.7 - 0.1388 * tilt + 0.001497 * tilt ** 2)
        k_ground = iam(cfg, 90 - 0.5788 * tilt + 0.002693 * tilt ** 2)
    k_beam = iam(cfg, np.degrees(np.arccos(np.clip(ct, 0, 1))))
    dust = cfg["site"]["soiling_factor"]
    rest = k_sky * diffuse + k_ground * ground
    shade = shaded_fraction(alt, az, tilt, g, pitch, cfg["collector"]["length_m"])
    return dict(G=beam + diffuse + ground, S=dust * (k_beam * beam + rest),
                S_shaded=dust * (k_beam * beam * (1 - shade) + rest), shade=shade, beam=beam)


def required_pitch(cfg, tilt, surface_azimuth):
    """Smallest row spacing without beam shading between the chosen hours of the chosen day.

    D = d1 + d2 = W sin(b) cos(gs - g) / tan(alpha_s) + W cos(b)
    W = length of the collector up the slope, b = tilt from the horizontal
    """
    o, L = cfg["orientation"], cfg["collector"]["length_m"]
    n = sum(MONTH_DAYS[:int(o["shading_month"]) - 1]) + o["shading_day"]
    hours = np.linspace(o["shading_start_h"], o["shading_end_h"], 73)
    alt, az = sun_position(config.weather(cfg["site"]["city"])["lat"], n, hours)
    if alt.min() < 1:
        raise config.InputError("The sun is below the horizon during part of the shading window - shorten it")
    tilt, g = (np.asarray(x, float)[..., None] for x in (tilt, surface_azimuth))
    shadow = np.maximum(0, L * sin(tilt) * cos(az - g) * cos(alt) / sin(alt)).max(axis=-1)
    return L * cos(tilt[..., 0]) + np.maximum(shadow, o["min_aisle_m"])
