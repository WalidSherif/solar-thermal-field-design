// Python in the browser: loads Pyodide and the program, then answers the page one question after the other.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const quiet = { messageCallback() {} };
let python, bridge, drawing;                                             // drawing: matplotlib, loaded after the first design is possible

async function start() {
  postMessage({ stage: "Loading Python (1 of 3)" });
  const program = fetch("program.json").then(r => { if (!r.ok) throw new Error("program.json is missing"); return r.json(); });
  python = await loadPyodide({ env: { HOME: "/home/pyodide", MPLBACKEND: "Agg" } });
  postMessage({ stage: "Loading NumPy (2 of 3)" });
  await python.loadPackage("numpy", quiet);
  postMessage({ stage: "Starting the program (3 of 3)" });
  for (const [name, text] of Object.entries(await program)) {
    python.FS.mkdirTree(`/project/${name}`.replace(/\/[^/]*$/, "")); python.FS.writeFile(`/project/${name}`, text);
  }
  python.runPython("import sys; sys.path.insert(0, '/project')");
  bridge = python.pyimport("bridge"); bridge.post = text => postMessage({ progress: JSON.parse(text) });
  drawing = python.loadPackage("matplotlib", quiet); drawing.catch(() => {});
  postMessage({ stage: "" });
}
const started = start();
started.catch(e => postMessage({ failed: String(e?.message || e) }));

async function reply({ id, path, body, group, name }) {
  await started;
  if (group || ["/api/drawings", "/api/study", "/api/save"].includes(path)) await drawing;
  if (group) {
    const png = bridge.tool.png(group, name); if (!png) return postMessage({ id, error: "This drawing is not available." });
    const bytes = png.toJs(); png.destroy(); return postMessage({ id, answer: bytes }, [bytes.buffer]);
  }
  if (path === "/api/save") {
    const pair = bridge.save(JSON.stringify(body)), [file, content] = pair.toJs(); pair.destroy();
    return postMessage({ id, answer: { file, content } }, [content.buffer]);
  }
  const answer = JSON.parse(bridge.answer(path, JSON.stringify(body)));
  postMessage(answer.error && path !== "/api/study" ? { id, error: answer.error } : { id, answer });
  bridge.work();
}
let last = Promise.resolve();
onmessage = e => { last = last.then(() => reply(e.data)).catch(error => postMessage({ id: e.data.id, error: String(error?.message || error) })); };
