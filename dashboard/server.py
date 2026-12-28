"""Dashboard of the design tool: a small web server on this computer that shows web/index.html in its own window.

Nothing is calculated here. Every number comes from the functions in solar_field/, and the page only displays it.
No internet and no extra packages are needed. The server answers this computer only and stops when the page is closed.
"""
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import numpy as np

from solar_field import config
from solar_field.calculation import design, simulate, solar
from solar_field.reporting import summary
from solar_field.studies import parametric, validate

WEB = Path(__file__).parent / "web"
FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/app.js": ("app.js", "text/javascript"), "/charts.js": ("charts.js", "text/javascript"),
         "/scene.js": ("scene.js", "text/javascript"), "/names.js": ("names.js", "text/javascript")}
CHOICES = {"site.irradiance_model": ["nasa", "clearsky"], "collector.pressure_drop_model": ["geometry", "coefficients"],
           "fluid.type": ["water", "custom"], "fixed_field.control": ["variable", "constant"]}
DRAWINGS = {"system": "System diagram", "layout": "Field layout", "design": "Selected design", "alternatives": "Series–parallel arrangements",
            "tilt_spacing": "Tilt, azimuth and row spacing", "daily_profiles": "Summer and winter days", "year": "Monthly heat and efficiency"}
HOURS = np.arange(4, 20.01, 1 / 6)                          # times for the sun in the 3D view, every 10 minutes


def plain(x):
    """numpy values and nan -> something JSON can hold."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [plain(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, float, np.integer, np.floating)):
        return round(float(x), 5) if np.isfinite(x) else None
    return x


def show(v):
    if isinstance(v, list):
        return ", ".join(show(x) for x in v)
    return f"{v:g}" if isinstance(v, float) else str(v)


class Tool:
    """The current state of the program behind the page."""

    def __init__(self, inputs=None):
        self.path = inputs or config.ROOT / "inputs.ini"
        self.cfg = config.load(inputs)
        self.lock = threading.Lock()                        # one calculation at a time
        self.drawings = (None, {})                          # inputs they belong to, figures
        self.study = dict(running=False, done=0, total=1, text="", error=None, key=None, figures={}, rows=[])

    def changed(self, changes):
        cfg = config.with_changes(self.cfg, {k: str(v) for k, v in changes.items()})
        config.check(cfg)
        return cfg

    def notes(self):
        """The comment above each input in inputs.ini explains it on the page."""
        notes, section, text = {}, None, []
        for line in Path(self.path).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith((";", "#")):
                text.append(line[1:].strip())
            elif line.startswith("["):
                section, text = line.strip("[]"), []
            elif "=" in line:
                notes[f"{section}.{line.split('=')[0].strip()}"] = " ".join(t for t in text if t)
                text = []
        return notes

    # ---- answers to the page
    def inputs(self):
        cities = {}
        for name in config.cities():
            w = config.weather(name)
            cities[name] = dict(place=config.PLACE.get(name, name), lat=w["lat"], lon=w["lon"], source=w["source"],
                                sun=w["GHI"].sum(1) / 1000)                                   # kWh/m2 on a mean day
        notes = self.notes()
        return dict(cities=cities, months=config.MONTHS,
                    inputs=[dict(name=f"{s}.{k}", value=show(v), note=notes.get(f"{s}.{k}", ""),
                                 choices=list(cities) if (s, k) == ("site", "city") else CHOICES.get(f"{s}.{k}"))
                            for s, d in self.cfg.items() for k, v in d.items()])

    def sun(self, cfg, fields):
        """Sun positions of every month and of the shading day, and how much each field is shaded then."""
        o, lat = cfg["orientation"], config.weather(cfg["site"]["city"])["lat"]
        check = sum(solar.MONTH_DAYS[:int(o["shading_month"]) - 1]) + o["shading_day"]
        days = []
        for n in [*solar.MEAN_DAY, check]:
            alt, az = solar.sun_position(lat, n, HOURS)
            days.append(dict(altitude=alt, azimuth=az))
        for f in fields:
            f["shade"] = [solar.shaded_fraction(d["altitude"], d["azimuth"], f["tilt"], f["azimuth"], f["pitch"],
                                                cfg["collector"]["length_m"]) for d in days]
        return dict(hours=HOURS, days=days, check=f"{o['shading_day']:g} {config.MONTHS[int(o['shading_month']) - 1]}")

    def performance(self, cfg, field, best=None):
        y = simulate.year(cfg, field)
        keys = ("G", "t_amb", "heat", "used", "unmet", "surplus", "demand", "t_out", "eta", "shade")
        days = []
        for m in range(1, 13):
            d = simulate.day(cfg, field, m)
            days.append({k: np.broadcast_to(d[k], 24) for k in keys})
        same = best and field["collectors"] == best["collectors"]
        for m in [*y["months"], y["total"]]:                 # heat given to the process or removed by the cooler / irradiation
            m["eta"] = (m["used"] + m["surplus"]) / m["irradiation"]
        return dict(days=days, months=y["months"], total=y["total"], warnings=y["warnings"],
                    heat_cost=simulate.heat_cost(cfg, best["capex"], y["total"]) if same else None)

    def design(self, cfg):
        with self.lock:
            r = design.optimise(cfg)
            best, table = r["best"], r["table"]
            out = dict(best=best, table=table, warnings=list(r["warnings"]), case=self.case(cfg))
            if best is None:
                return out
            fields = [best] + [a for a in table if a["feasible"]]
            for f in fields:
                T, _, eta = design.profile(cfg, f)
                f["temperatures"], f["efficiencies"] = T, eta
            out["costs"], out["limits"] = design.costs(cfg, best), self.limits(cfg, best)
            out["terms"], out["crf"] = design.objective_terms(cfg, best), design.recovery_factor(cfg)
            out["sun"] = self.sun(cfg, fields)
            try:
                field = simulate.fixed_field(config.with_changes(cfg, self.all_auto(cfg)), r)
                out["performance"] = self.performance(cfg, field, best)
            except config.InputError as e:
                out["warnings"].append(str(e))
            return out

    @staticmethod
    def limits(cfg, b):
        """Bounds and constraints of the optimization: (quantity, symbol, limit, value, unit, status)."""
        o, c, l, p = cfg["orientation"], cfg["collector"], cfg["land"], cfg["process"]

        def bound(name, symbol, low, high, value, unit, fixed=False):
            at = min(abs(value - low), abs(value - high)) < 1e-6
            return (name, symbol, "–" if fixed else f"{low:g} to {high:g}", f"{value + 0:g}", unit, "fixed input" if fixed else "at the bound" if at else "interior")

        def below(name, symbol, limit, value, unit, digits):
            return name, symbol, f"≤ {limit:g}", f"{value:.{digits}f}", unit, "inactive" if value < 0.999 * limit else "active"

        low, high, flow = c["flow_min_Lh"], c["flow_max_Lh"], b["flow_Lh"]
        wide, deep = l["available_width_m"], l["available_depth_m"]
        return [
            bound("Tilt", "β", o["tilt_min"], o["tilt_max"], b["tilt"], "°", o["tilt"] != "auto"),
            bound("Azimuth", "γ", -o["azimuth_limit"], o["azimuth_limit"], b["azimuth"], "°", o["azimuth"] != "auto"),
            bound("Collectors in series", "N_s", 1, cfg["optimizer"]["max_series"], b["series"], ""),
            bound("Strings in one row", "n_r", 1, 40, b["per_row"], ""),
            ("Heat delivered", "Q̇_field", f"≥ {p['heat_load_kW']:g}", f"{b['heat_W'] / 1000:.0f}", "kW", "limiting"),
            ("Flow in a string", "V̇_string", f"{low:g} to {high:g}", f"{flow:.0f}", "L/h",
             "inactive" if 1.001 * low < flow < 0.999 * high else "active"),
            below("Water temperature", "T_o,N_s", c["max_temperature_C"], b["T_field_out"], "°C", 0),
            below("Pressure drop", "Δp", c["max_pressure_bar"], b["dp"] / 1e5, "bar", 2),
            below("Velocity in the main pipe", "v", cfg["piping"]["max_velocity_ms"], b["v_main"], "m/s", 2),
            ("Sides of the land", "L_x × L_y", f"≤ {wide:g} × {deep:g}", f"{b['site_width']:.1f} × {b['site_depth']:.1f}", "m",
             "inactive" if b["site_width"] < 0.999 * wide and b["site_depth"] < 0.999 * deep else "active")]

    @staticmethod
    def all_auto(cfg):
        """The page shows the year of the new design, so a field typed in [fixed_field] must not replace it."""
        return {f"fixed_field.{k}": "auto" for k in ("series", "parallel_strings", "strings_per_row", "tilt", "azimuth",
                                                     "row_pitch_m", "flow_kgs")}

    def evaluate(self, cfg):
        with self.lock:
            field = simulate.fixed_field(cfg)
            return dict(field=field, sun=self.sun(cfg, [field]), performance=self.performance(cfg, field),
                        warnings=config.check(cfg), case=self.case(cfg))

    @staticmethod
    def case(cfg):
        """The inputs that the 3D view draws or names."""
        s, p, c, l = cfg["site"], cfg["process"], cfg["collector"], cfg["land"]
        return dict(city=s["city"], month=s["month"], load=p["heat_load_kW"], inlet=p["feed_inlet_C"], outlet=p["outlet_C"],
                    collector=c["name"], width=c["width_m"], length=c["length_m"], gap=l["gap_between_collectors_m"],
                    header=l["header_space_m"], edge=l["edge_margin_m"], land_width=l["available_width_m"],
                    land_depth=l["available_depth_m"], pump=cfg["pump"]["name"], start=p["operating_start_h"],
                    end=p["operating_end_h"], summer=cfg["fixed_field"]["summer_month"], winter=cfg["fixed_field"]["winter_month"])

    def make_drawings(self, changes, existing):
        key = json.dumps([changes, existing], sort_keys=True)
        cfg = self.changed(changes)
        with self.lock:
            if self.drawings[0] != key:
                out = summary.evaluate(cfg) if existing else summary.analyse(cfg)
                self.drawings = (key, out["figures"], out, cfg)
        return dict(figures=[dict(name=k, title=DRAWINGS[k]) for k in self.drawings[1]])

    def start_study(self, changes):
        cfg, s = self.changed(changes), self.study
        if s["running"]:
            return self.progress()
        titles = {"param_" + n.split(".")[1]: parametric.title(n) for n in cfg["parametric"]}
        titles.update(param_city_month="design month and city", sensitivity_tornado=f"sensitivity to ±{100 * cfg['combined']['tornado_change']:g} % of each input",
                      sensitivity_combined="feed inlet and outlet temperature combined")
        s.update(running=True, done=0, total=1, text="", error=None, figures={}, titles=titles,
                 key=json.dumps(changes, sort_keys=True))

        def run():
            try:
                with self.lock:
                    s["figures"], s["rows"] = parametric.run(cfg, lambda i, n, t: s.update(done=i, total=n, text=t))
            except Exception as e:
                s["error"] = str(e)
            s["running"] = False
        threading.Thread(target=run, daemon=True).start()
        return self.progress()

    def progress(self):
        s = self.study
        return dict(running=s["running"], done=s["done"], total=s["total"], text=s["text"], error=s["error"], key=s["key"],
                    figures=[] if s["running"] else [dict(name=k, title=s["titles"].get(k, k)) for k in s["figures"]])

    def png(self, group, name):
        figures = self.study["figures"] if group == "study" else self.drawings[1]
        if name not in figures:
            return None
        data = io.BytesIO()
        with self.lock:
            figures[name].savefig(data, dpi=130, bbox_inches="tight")
        return data.getvalue()

    def validate(self, changes):
        cfg = self.changed(changes)
        with self.lock:
            rows = validate.run(cfg)
        return dict(rows=[dict(zip(("group", "name", "hand", "program", "unit", "limit", "ok"), r)) for r in rows])

    def save(self, changes, existing, open_folder):
        self.make_drawings(changes, existing)
        _, _, out, cfg = self.drawings
        s, p = cfg["site"], cfg["process"]
        name = f"{s['city']}_{config.MONTHS[int(s['month']) - 1]}_{p['heat_load_kW']:g}kW_{datetime.now():%Y-%m-%d_%H-%M-%S}"
        folder = config.ROOT / "outputs" / "saved" / name
        with self.lock:
            summary.save(folder, cfg, out)
            same = self.study["key"] == json.dumps(changes, sort_keys=True)
            if same and self.study["figures"]:
                summary.save(folder, cfg, study=(self.study["figures"], self.study["rows"]))
        lines = [f"{k} = {v}" for k, v in sorted(changes.items())] or ["none: all values are those of inputs.ini"]
        (folder / "changed_inputs.txt").write_text("\n".join(lines), encoding="utf-8")
        if open_folder and hasattr(os, "startfile"):
            os.startfile(folder)
        elif open_folder and sys.platform == "darwin":      # Mac
            subprocess.Popen(["open", str(folder)])
        return dict(folder=str(folder.relative_to(config.ROOT)))


def handler(tool, server_state):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def send(self, body, kind="application/json", code=200):
            if kind == "application/json":
                body = json.dumps(plain(body)).encode()
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8" if kind.startswith("text") else kind)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def own_page(self):
            """Only this computer's own page may use the server, not another web site open in the browser."""
            host = f"{self.headers.get('Host', '')}"
            port = self.server.server_port
            origin = self.headers.get("Origin")
            return host in (f"127.0.0.1:{port}", f"localhost:{port}") and origin in (None, f"http://{host}")

        def do_GET(self):
            url = urlparse(self.path)
            if not self.own_page():
                return self.send({"error": "not allowed"}, code=403)
            if url.path in FILES:
                name, kind = FILES[url.path]
                return self.send((WEB / name).read_bytes(), kind)
            if url.path == "/api/inputs":
                return self.send(tool.inputs())
            if url.path == "/api/progress":
                return self.send(tool.progress())
            if url.path == "/api/figure":
                q = parse_qs(url.query)
                png = tool.png(q.get("group", [""])[0], q.get("name", [""])[0])
                return self.send(png, "image/png") if png else self.send({"error": "no such figure"}, code=404)
            if url.path == "/api/open":
                return self.stay()
            self.send({"error": "not found"}, code=404)

        def stay(self):
            """An answer that never ends: when it breaks, the page has been closed."""
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.close_connection = True
            server_state["pages"] += 1
            server_state["seen"] = True
            try:
                while True:
                    self.wfile.write(b": open\n\n")
                    self.wfile.flush()
                    time.sleep(1)
            except OSError:
                pass
            finally:
                server_state["pages"] -= 1
                server_state["left"] = time.time()

        def do_POST(self):
            if not self.own_page() or self.headers.get("Content-Type") != "application/json":
                self.close_connection = True                # its text was not read, so the connection cannot be used again
                return self.send({"error": "not allowed"}, code=403)
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
                changes, existing = d.get("changes", {}), bool(d.get("existing"))
                job = {"/api/design": lambda: tool.design(tool.changed(changes)),
                       "/api/evaluate": lambda: tool.evaluate(tool.changed(changes)),
                       "/api/drawings": lambda: tool.make_drawings(changes, existing),
                       "/api/study": lambda: tool.start_study(changes),
                       "/api/validate": lambda: tool.validate(changes),
                       "/api/save": lambda: tool.save(changes, existing, d.get("open", True))}.get(self.path)
                if job is None:
                    return self.send({"error": "not found"}, code=404)
                self.send(job())
            except config.InputError as e:
                self.send({"error": str(e)}, code=400)
            except ConnectionError:                         # the page was closed before the answer
                raise
            except Exception as e:
                self.send({"error": f"The calculation stopped. Please check the inputs. ({type(e).__name__}: {e})"}, code=400)
    return Handler


def open_window(url):
    """Edge or Chrome without tabs and address bar looks like a normal program; otherwise the usual browser."""
    places = [os.environ.get(v, "") for v in ("ProgramFiles(x86)", "ProgramFiles", "LocalAppData")]
    programs = [Path(p) / rest for rest in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")
                for p in places if p]
    programs += [Path(p) for p in map(shutil.which, ("google-chrome", "chromium", "microsoft-edge")) if p]
    for exe in programs:
        if exe.exists():
            subprocess.Popen([str(exe), f"--app={url}#window", "--window-size=1500,940"], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
            return
    webbrowser.open(url)


def start(inputs=None, port=0, window=True):
    state = dict(pages=0, seen=False, left=0.0)
    server = ThreadingHTTPServer(("127.0.0.1", port), handler(Tool(inputs), state))
    server.daemon_threads = True
    url = f"http://127.0.0.1:{server.server_port}/"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"The dashboard is open at {url}\nClose its window, or press Ctrl+C here, to stop.", flush=True)
    if window:
        open_window(url)
    try:
        while not (window and state["seen"] and state["pages"] == 0 and time.time() - state["left"] > 5):
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    server.shutdown()

