"""Runs in the browser of the visitor: answers the online page with the same program as the local dashboard."""
import importlib.util
import json
import shutil
import sys
import threading
import types


def on_first_use(name):
    """Import a module only when it is needed: the drawings need matplotlib, the design does not."""
    spec = importlib.util.find_spec(name)
    spec.loader = importlib.util.LazyLoader(spec.loader)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    parent, _, short = name.rpartition(".")
    setattr(sys.modules[parent], short, module)


on_first_use("solar_field.reporting.plots")

from dashboard import server                                # noqa: E402
from solar_field import config                              # noqa: E402

waiting = []                                                # work that starts after the answer has been sent


class Later:
    """Takes the place of a thread, which this browser program does not have."""

    def __init__(self, target, daemon=None):
        self.start = lambda: waiting.append(target)


class Study(dict):
    """The state of the parametric study: every update is sent to the page."""

    def update(self, *args, **new):
        super().update(*args, **new)
        send_progress()


def send_progress():
    post(json.dumps(server.plain(tool.progress())))


server.threading = types.SimpleNamespace(Lock=threading.Lock, Thread=Later)
post = print                                                # worker.js puts its own function here
tool = server.Tool()
tool.study = Study(tool.study)


def answer(path, body):
    d = json.loads(body)
    changes, existing = d.get("changes", {}), bool(d.get("existing"))
    try:
        job = {"/api/design": lambda: tool.design(tool.changed(changes)),
               "/api/evaluate": lambda: tool.evaluate(tool.changed(changes)),
               "/api/drawings": lambda: tool.make_drawings(changes, existing),
               "/api/study": lambda: tool.start_study(changes),
               "/api/validate": lambda: tool.validate(changes)}[path]
        return json.dumps(server.plain(job()))
    except config.InputError as e:
        return json.dumps({"error": str(e)})
    except Exception as e:
        return json.dumps({"error": f"The calculation stopped. Please check the inputs. ({type(e).__name__}: {e})"})


def save(body):
    """The results folder of the local dashboard as one zip file: (name, content)."""
    d = json.loads(body)
    folder = config.ROOT / tool.save(d.get("changes", {}), bool(d.get("existing")), False)["folder"]
    archive = shutil.make_archive(str(folder), "zip", folder)
    with open(archive, "rb") as f:
        content = f.read()
    shutil.rmtree(folder)
    config.Path(archive).unlink()
    return f"{folder.name}.zip", content


def work():
    """The parametric study, after the page knows that it has started."""
    while waiting:
        waiting.pop(0)()
        send_progress()
