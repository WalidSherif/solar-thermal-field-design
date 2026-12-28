"""Reads inputs.ini, the weather files and the pipe table. No engineering happens here."""
import configparser
import copy
import csv
from functools import lru_cache
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
WORDS = {"site.city", "site.irradiance_model", "collector.name", "collector.pressure_drop_model", "fluid.type", "pump.name",
         "fixed_field.control"}                             # inputs that are words, not numbers
AUTO = {"site.ambient_temperature_C", "collector.diffuse_iam", "orientation.tilt", "orientation.azimuth", "orientation.row_pitch_m",
        "fixed_field.series", "fixed_field.parallel_strings", "fixed_field.strings_per_row", "fixed_field.tilt",
        "fixed_field.azimuth", "fixed_field.row_pitch_m", "fixed_field.flow_kgs"}       # inputs that may be "auto"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
PLACE = {"Sharkia": "10th of Ramadan, Sharkia", "PortSaid": "Port Said"}               # names shown for these sites


class InputError(ValueError):
    """An input the user has to correct."""


def parse(text):
    """'400' -> 400.0, '1, 2' -> [1.0, 2.0], 'auto' -> 'auto'."""
    text = str(text).strip()
    if "," in text:
        return [parse(t) for t in text.split(",") if t.strip()]
    try:
        return float(text)
    except ValueError:
        return text


def load(path=None):
    """Return the inputs as cfg[section][key]."""
    cp = configparser.ConfigParser(inline_comment_prefixes=None, comment_prefixes=(";", "#"))
    cp.optionxform = str                                    # keep upper/lower case of the keys
    if not cp.read(path or ROOT / "inputs.ini", encoding="utf-8"):
        raise InputError(f"Input file not found: {path}")
    return {s: {k: parse(v) for k, v in cp[s].items()} for s in cp.sections()}


def typed(name, text):
    """The value of a text typed by the user. A word is refused where the program needs a number."""
    value = parse(text)
    if name in WORDS:
        return str(text).strip()
    if name.startswith(("parametric.", "combined.")) or (name in AUTO and value == "auto"):
        return value
    if not all(isinstance(v, float) and np.isfinite(v) for v in (value if isinstance(value, list) else [value])):
        raise InputError(f"{name} must be a number" + (' or "auto"' if name in AUTO else ""))
    return value


def with_changes(cfg, changes):
    """Copy of cfg with {'section.key': value} replaced. Used by the window and the studies."""
    new = copy.deepcopy(cfg)
    for name, value in changes.items():
        section, _, key = name.partition(".")
        if section not in new or key not in new[section]:
            raise InputError(f"Unknown input '{name}'")
        new[section][key] = typed(name, value) if isinstance(value, str) else value
    return new


def cities():
    return sorted(p.stem for p in (ROOT / "data" / "weather").glob("*.csv"))


@lru_cache(maxsize=None)
def weather(city):
    """Mean day of every month: arrays [month 0-11, hour 0-23] plus latitude and longitude."""
    path = ROOT / "data" / "weather" / f"{city}.csv"
    if not path.exists():
        raise InputError(f"No weather file for '{city}'. Available: {', '.join(cities())}")
    lines = path.read_text(encoding="utf-8").splitlines()
    info = dict(l[2:].split("=", 1) for l in lines if l.startswith("#") and "=" in l)
    data = {k: np.zeros((12, 24)) for k in ("GHI", "DHI", "DNI", "T_amb", "wind")}
    for row in csv.DictReader(l for l in lines if not l.startswith("#")):
        for k in data:
            data[k][int(row["month"]) - 1, int(row["hour"])] = float(row[k])
    return {**data, "lat": float(info["latitude"]), "lon": float(info["longitude"]), "source": info["source"]}


@lru_cache(maxsize=None)
def pipes():
    lines = (ROOT / "data" / "pipes.csv").read_text(encoding="utf-8").splitlines()
    rows = list(csv.DictReader(l for l in lines if not l.startswith("#")))
    return {k: np.array([float(r[k]) for r in rows]) for k in rows[0]}


def check(cfg):
    """Stop on impossible inputs, return warnings for unusual ones."""
    p, c, s = cfg["process"], cfg["collector"], cfg["site"]
    weather(s["city"])
    number = lambda sec, key: isinstance(cfg[sec][key], (int, float))
    for sec, key in [("process", "heat_load_kW"), ("process", "feed_inlet_C"), ("process", "outlet_C"),
                     ("process", "exchanger_approach_K"),
                     ("collector", "eta0"), ("collector", "a1"), ("collector", "a2"), ("site", "month")]:
        if not number(sec, key):
            raise InputError(f"{sec}.{key} must be a number")
    for name in ("collector.width_m", "collector.length_m", "land.available_width_m", "land.available_depth_m"):
        sec, key = name.split(".")
        if not number(sec, key) or cfg[sec][key] <= 0:
            raise InputError(f"{name} must be a positive number")
    if not number("cost", "collector_price") or cfg["cost"]["collector_price"] < 0:
        raise InputError("cost.collector_price must not be negative")
    if s["month"] not in range(1, 13):
        raise InputError("site.month must be a whole number from 1 to 12")
    if s["irradiance_model"] not in ("nasa", "clearsky"):
        raise InputError("site.irradiance_model must be nasa or clearsky")
    if p["outlet_C"] <= p["feed_inlet_C"]:
        raise InputError("The outlet temperature must be higher than the feed inlet temperature")
    if p["heat_load_kW"] <= 0:
        raise InputError("The heat load must be positive")
    if p["sizing_end_h"] - p["sizing_start_h"] < 1 or p["operating_end_h"] - p["operating_start_h"] < 1:
        raise InputError("Operating and sizing windows must be at least one hour long")
    if not 0 < c["eta0"] <= 1 or c["a1"] < 0 or c["a2"] < 0:
        raise InputError("Collector: eta0 must be between 0 and 1, a1 and a2 must not be negative")
    if p["exchanger_approach_K"] < 0:
        raise InputError("The heat exchanger temperature difference must not be negative")
    if cfg["fluid"]["type"] == "water" and not 0 <= p["feed_inlet_C"] < p["outlet_C"] + p["exchanger_approach_K"] <= 100:
        raise InputError("Water property table covers 0-100 C only (outlet temperature + heat exchanger difference)")
    flow, head = cfg["pump"]["curve_flow_m3h"], cfg["pump"]["curve_head_m"]
    if not isinstance(flow, list) or not isinstance(head, list) or len(flow) != len(head) or sorted(flow) != flow:
        raise InputError("Pump curve: give the same number of flows (rising) and heads")
    warn = []
    if not 60 <= p["outlet_C"] <= 85:
        warn.append(f"Outlet temperature {p['outlet_C']:g} C is outside the project range 60-85 C")
    if not 200 <= p["heat_load_kW"] <= 700:
        warn.append(f"Heat load {p['heat_load_kW']:g} kW is outside the project range 200-700 kW")
    return warn
