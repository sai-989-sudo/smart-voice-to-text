const assert = require("node:assert");
const { spawn } = require("node:child_process");
const { once } = require("node:events");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");

const PORT = 18080;
const url = `http://127.0.0.1:${PORT}/api/patients`;

async function start(folder) {
  const app = spawn("node", ["demo.js"], { cwd: path.join(__dirname, ".."), env: { ...process.env, PORT, RECORDS_DIR: folder } });
  let said = "";
  for (const stream of [app.stdout, app.stderr]) stream.on("data", (text) => (said += text));
  for (let i = 0; i < 300 && !said.includes("Database API"); i++) {
    assert.equal(app.exitCode, null, said);
    await new Promise((done) => setTimeout(done, 100));
  }
  return app;
}
const names = async () => (await (await fetch(url)).json()).map((p) => p.name);

test("records are still there after a normal stop and after a crash", { timeout: 120000 }, async () => {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "records-"));
  let app;
  try {
    for (const [signal, name, before] of [["SIGTERM", "First", []], ["SIGKILL", "Second", ["First"]], ["SIGTERM", "Third", ["Second", "First"]]]) {
      app = await start(folder);
      assert.deepEqual(await names(), before);
      await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ name }) });
      const stopped = once(app, "exit");
      app.kill(signal);
      await stopped;
    }
  } finally {
    app?.kill("SIGKILL");
    fs.rmSync(folder, { recursive: true, force: true, maxRetries: 20, retryDelay: 200 });
  }
});
