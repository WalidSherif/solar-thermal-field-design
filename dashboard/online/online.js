// Takes the place of the local server. The answers of the base case are stored with the page; all others are calculated in this browser.
const base = fetch("base.json").then(r => { if (!r.ok) throw new Error("base.json is missing"); return r.json(); });
const worker = new Worker("./worker.js", { type: "module" });
const STOPPED = "The program has stopped or could not be loaded. Check the internet connection and open this page again. The base case is still available.";
const STORED = { "/api/design": "design", "/api/evaluate": "evaluate", "/api/validate": "validate" };
const open = new Map(), from = { design: "new", study: "study" };          // from: folder of the stored drawings, or null when they come from the program
let count = 0, failed = false, progress = null;

const line = document.querySelector("#engine");
function stop(reason) {
  console.error(reason); failed = true; line.hidden = false; line.textContent = "Only the base case is available"; line.title = STOPPED;
  for (const { bad } of open.values()) bad(new Error(STOPPED)); open.clear();
}
worker.onerror = e => stop(e.message || "worker");
worker.onmessage = ({ data }) => {
  if ("stage" in data) { line.hidden = !data.stage; line.textContent = data.stage; }
  else if (data.failed) stop(data.failed);
  else if (data.progress) progress = data.progress;
  else { const wait = open.get(data.id); open.delete(data.id); if ("error" in data) wait?.bad(new Error(data.error)); else wait?.good(data.answer); }
};
const call = question => new Promise((good, bad) => {
  if (failed) return bad(new Error(STOPPED));
  open.set(++count, { good, bad }); worker.postMessage({ id: count, ...question });
});

export const stored = body => !Object.keys(body?.changes || {}).length;
export async function ask(path, body) {
  const known = await base;
  if (path === "/api/inputs") return known.inputs;
  if (path === "/api/progress") return progress || known.study;
  if (path === "/api/save") {
    const { file, content } = await call({ path, body }), link = document.createElement("a");
    link.href = URL.createObjectURL(new Blob([content], { type: "application/zip" })); link.download = file; link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 60000); return { folder: file };
  }
  if (stored(body)) {
    if (STORED[path]) return structuredClone(known[STORED[path]]);
    if (path === "/api/drawings") { from.design = body.existing ? "existing" : "new"; return known.drawings[from.design]; }
    if (path === "/api/study" && !progress?.running) { progress = null; from.study = "study"; return known.study; }
  }
  const answer = await call({ path, body });
  if (path === "/api/drawings") from.design = null;
  if (path === "/api/study") { from.study = null; progress ||= answer; }
  return answer;
}

let shown = null;
export async function picture(group, name) {
  if (from[group]) return `figures/${from[group]}/${name}.png`;
  const png = await call({ group, name }); if (shown) URL.revokeObjectURL(shown);
  return shown = URL.createObjectURL(new Blob([png], { type: "image/png" }));
}
