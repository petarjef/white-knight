// Runs the app's Python review logic in the browser, away from the page's own thread.
import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.mjs";

const ready = (async () => {
  const [python, archive] = await Promise.all([
    loadPyodide(),
    fetch(new URL("../core.zip?v=d3c9473584", import.meta.url)).then((response) => {
      if (!response.ok) throw new Error(`core.zip: ${response.status}`);
      return response.arrayBuffer();
    }),
  ]);
  python.unpackArchive(archive, "zip", { extractDir: "/app" });
  return python.runPython("import sys; sys.path.insert(0, '/app')\nfrom whiteknight.core.review import call\ncall");
})();

self.onmessage = async ({ data: { id, name, args } }) => {
  try {
    const call = await ready;
    self.postMessage({ id, answer: call(name, JSON.stringify(args)) });
  } catch (error) {
    self.postMessage({ id, failure: String(error) });
  }
};
