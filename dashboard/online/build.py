"""Makes the web page of the dashboard in the folder docs.

    python dashboard/online/build.py            everything (about 25 s)
    python dashboard/online/build.py --pages    only the page files, when no number has changed

The page, the 3D view and the calculation are the files of the local dashboard. Only the local server is replaced:
online.js and worker.js run the same Python program in the browser of the visitor. Run this again after a change of
inputs.ini or of the program, then commit the folder docs.
"""
import json
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SITE = ROOT / "docs"                                       # GitHub Pages serves this folder
sys.path.insert(0, str(ROOT))

from dashboard import server                                # noqa: E402

PROGRAM = ["inputs.ini", "data/pipes.csv", "dashboard/__init__.py", "dashboard/server.py", "solar_field/__init__.py",
           "solar_field/config.py", "solar_field/calculation/*.py", "solar_field/reporting/__init__.py",
           "solar_field/reporting/plots.py", "solar_field/reporting/summary.py", "solar_field/studies/__init__.py",
           "solar_field/studies/parametric.py", "solar_field/studies/validate.py", "data/weather/*.csv"]
ABOUT = "Design of a solar thermal collector field: layout in 3D, optimization, cost, annual performance, parametric study and validation."
CHANGES = {
    "index.html": [
        ('href="/style.css"', 'href="style.css"'), ('src="/app.js"', 'src="app.js"'),
        ("<title>Solar Thermal Field Design</title>", f'<title>Solar Thermal Field Design</title>\n<meta name="description" content="{ABOUT}">'),
        ('<button id="save">', '<p id="engine" role="status">Loading Python (1 of 3)</p>\n  <button id="save">'),
        ("The study takes about 20 seconds.", "The study takes about one minute."),
        ("Changes apply to this session. The file inputs.ini is not altered.", "Changes apply only to this page.")],
    "app.js": [
        ('from "/scene.js"', 'from "./scene.js"'), ('from "/charts.js"', 'from "./charts.js"'),
        ('from "/names.js";', 'from "./names.js";\nimport { ask, picture, stored } from "./online.js";'),
        ("""async function ask(path, body) {
  const r = await fetch(path, body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
    .catch(() => { throw new Error("The program has stopped. Start it again and open this page anew."); });
  const d = await r.json(); if (!r.ok) throw new Error(d.error); return d;
}
""", ""),
        ("$(\"#took\").textContent = `Calculated in", "$(\"#took\").textContent = stored(body) ? \"Base case, calculated in advance\" : `Calculated in"),
        ("fig.replaceChildren(el(\"img\", { src: `/api/figure?group=${group}&name=${f.name}&t=${stamp}`, alt: f.title }));",
         "const img = el(\"img\", { alt: f.title }); fig.replaceChildren(img); picture(group, f.name).then(url => { img.src = url; }).catch(e => fig.replaceChildren(el(\"p\", { textContent: plain(e.message) })));"),
        (", stamp = Date.now();", ";"),
        ('  new EventSource("/api/open");                                        // the program stops when this page is closed\n', ""),
        ("`Results saved in ${", "`Results downloaded: ${"),
        ('b.onclick = () => open(b.dataset.page); });',        # on a phone the inputs are above the page
         'b.onclick = () => { open(b.dataset.page); if (innerWidth <= 900) $("main").scrollIntoView(); }; });')],
    "style.css": [("* { box-sizing: border-box; }", """:root { color-scheme: light; }
#engine { margin-left: auto; color: #fff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; } #engine:not([hidden]) + #save { margin-left: 0; }
* { box-sizing: border-box; }"""),
                  ("nav { height: 36px; }", "nav { height: 36px; position: sticky; top: 0; z-index: 5; } main { scroll-margin-top: 36px; }")],
}


def adapted(name):
    text = (server.WEB / name).read_text(encoding="utf-8")
    for old, new in CHANGES.get(name, []):
        if text.count(old) != 1:
            raise SystemExit(f"{name} has changed. This text must occur once, but occurs {text.count(old)} times:\n{old}")
        text = text.replace(old, new)
    return text


def program():
    """The Python files, inputs and weather that the page needs, as {path: text}."""
    files = {p.relative_to(ROOT).as_posix(): p.read_text(encoding="utf-8") for pattern in PROGRAM for p in sorted(ROOT.glob(pattern))}
    files["bridge.py"] = (HERE / "bridge.py").read_text(encoding="utf-8")
    return files


def figures(tool, group, folder, names):
    for f in names:
        path = SITE / "figures" / folder / f"{f['name']}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(tool.png(group, f["name"]))


def base_answers():
    """The answers of the base case, so that the page shows them at once."""
    tool = server.Tool()
    out = dict(inputs=tool.inputs(), design=tool.design(tool.changed({})), evaluate=tool.evaluate(tool.changed({})),
               validate=tool.validate({}), drawings={})
    for folder, existing in (("new", False), ("existing", True)):
        out["drawings"][folder] = tool.make_drawings({}, existing)
        figures(tool, "design", folder, out["drawings"][folder]["figures"])
    return server.plain(out)


def base_study():
    """The parametric study of the base case."""
    tool = server.Tool()
    tool.start_study({})
    while tool.study["running"]:
        time.sleep(0.2)
    if tool.study["error"]:
        raise RuntimeError(tool.study["error"])
    out = tool.progress()
    figures(tool, "study", "study", out["figures"])
    return server.plain(out)


def lines(data):
    """JSON with one line for each entry."""
    return "{\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in data.items()) + "\n}\n"


def main():
    pages = {name: adapted(name) for name in ("index.html", "style.css", "app.js", "scene.js", "charts.js", "names.js")}
    pages.update({name: (HERE / name).read_text(encoding="utf-8") for name in ("online.js", "worker.js")})
    pages["program.json"], pages[".nojekyll"] = lines(program()), ""
    if "--pages" not in sys.argv:
        if SITE.exists():
            shutil.rmtree(SITE)
        SITE.mkdir()
        with ProcessPoolExecutor(2) as two:                 # side by side
            study, answers = two.submit(base_study), two.submit(base_answers)
            pages["base.json"] = lines({**answers.result(), "study": study.result()})
    for name, text in pages.items():
        (SITE / name).write_text(text, encoding="utf-8", newline="\n")
    files = [p for p in SITE.rglob("*") if p.is_file()]
    print(f"{SITE}: {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
