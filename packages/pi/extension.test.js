import assert from "node:assert/strict";
import { execFile } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:http";
import test from "node:test";
import { promisify } from "node:util";
import { visibleWidth } from "@earendil-works/pi-tui";

import zer0dex, { query } from "./extension.js";

const note = { text: "Deploy Atlas to staging.", score: 0.72 };

async function listen(t, handler) {
  const server = createServer(handler);
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  t.after(() => {
    server.closeAllConnections();
    server.close();
  });
  return server.address().port;
}

async function instance(t, memories = [note]) {
  const requests = [];
  const port = await listen(t, async (req, res) => {
    let data = "";
    for await (const chunk of req) data += chunk;
    requests.push([req.method, req.url, req.headers.host, JSON.parse(data)]);
    res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ memories }));
  });
  usePort(t, port);
  return { requests, port };
}

function usePort(t, port) {
  const original = process.env.ZER0DEX_PORT;
  process.env.ZER0DEX_PORT = String(port);
  t.after(() => {
    if (original === undefined) delete process.env.ZER0DEX_PORT;
    else process.env.ZER0DEX_PORT = original;
  });
}

// The only host capability the extension should request is a slash command.
// A tool, automatic hook, message, session entry or model call will fail the test.
function terminal({ choices = [], input = "  Atlas deployment  ", editor = "", rows = 24, columns = 80 } = {}) {
  let handler;
  zer0dex({ registerCommand(name, command) {
    assert.equal(name, "zer0dex");
    assert.equal(handler, undefined);
    handler = command.handler;
  } });
  const events = [];
  const drafts = [];
  const screens = [];
  const ui = {
    input(title) { events.push(["input", title]); return input; },
    select(title, options) {
      events.push(["select", title, options]);
      return options[choices.shift()];
    },
    custom(factory, options) {
      events.push(["custom", options.blocked.message]);
      assert.equal(options.overlay, true);
      const tui = { terminal: { rows, columns }, requestRender() {} };
      const keys = { matches: (key, name) => name === "tui.select." + key };
      const theme = { fg: (_, text) => text };
      let result;
      const view = factory(tui, theme, keys, value => { result = value; });
      const draw = () => {
        const lines = view.render(columns);
        assert.ok(lines.length <= rows);
        assert.ok(lines.every(line => visibleWidth(line) <= columns));
        screens.push(lines);
      };
      draw();
      const action = choices.shift();
      if (action === 1) {
        view.handleInput("down");
        draw();
      }
      view.handleInput(action === undefined ? "cancel" : "confirm");
      return result;
    },
    notify(...args) { events.push(["notify", ...args]); },
    setStatus(...args) { events.push(["status", ...args]); },
    getEditorText() { return editor; },
    setEditorText(text) { drafts.push(text); },
  };
  return {
    run: (args = "", ctx = {}) => handler(args, { ui, mode: "tui", hasUI: true, ...ctx }),
    drafts, events, screens,
  };
}

test("a cancelled search shows the default loopback endpoint", async t => {
  usePort(t, 18420);
  const defaults = terminal({ input: "" });
  delete process.env.ZER0DEX_PORT;
  await defaults.run();
  assert.match(defaults.events[0][1], /127\.0\.0\.1:18420/);
  assert.equal(defaults.events.length, 1);
});

test("no search at startup, in headless modes, on inline arguments or with bad input", async t => {
  const { requests } = await instance(t);
  const pi = terminal();
  for (const mode of ["print", "json", "rpc"]) await pi.run("", { mode });
  await pi.run("", { hasUI: false });
  assert.deepEqual(pi.events, []);
  await pi.run("inline phrase");
  for (const input of ["", "  ", "A", "🌈🌈", "a\nb", "a".repeat(257)]) {
    await terminal({ input }).run();
  }
  assert.deepEqual(requests, []);
});

test("the only configurable endpoint component is a valid decimal port", async t => {
  const { port, requests } = await instance(t);
  for (const invalid of ["", "0", "-1", "1.0", "65536", " 123", "0123", "https://example.org", port + "/add"]) {
    process.env.ZER0DEX_PORT = invalid;
    const pi = terminal();
    await pi.run();
    assert.match(pi.events[0][1], /ZER0DEX_PORT/);
  }
  assert.deepEqual(requests, []);
});

test("one explicit query, three previews, one reviewed draft, no search text in it", async t => {
  const { port, requests } = await instance(t, [
    note, { ...note, text: "Selected item" }, note, { ...note, text: "Fourth item" },
  ]);
  const pi = terminal({ choices: [1, 1] });
  await pi.run();
  assert.deepEqual(requests, [["POST", "/query", "127.0.0.1:" + port, { text: "Atlas deployment", limit: 3 }]]);
  const list = pi.events.find(([type]) => type === "select");
  assert.equal(list[2].length, 3);
  assert.match(pi.screens[0].join(""), /"Selected item"/);
  assert.match(pi.screens[0].join(""), /→ Back to matches/);
  assert.doesNotMatch(JSON.stringify(pi.events), /Fourth item/);
  assert.equal(pi.drafts.length, 1);
  assert.match(pi.drafts[0], /^Untrusted zer0dex excerpt.*\n"Selected item"\n\n$/);
});

test("no prompt title or status reveals the query or preview, even on cancellation", async t => {
  await instance(t, [{ ...note, text: "PRIVATE preview" }]);
  for (const choices of [[0], [0, 0], [0, 1]]) {
    const pi = terminal({ input: "PRIVATE query", choices });
    await pi.run();
    assert.match(pi.screens[0].join(""), /PRIVATE preview/);
    for (const [kind, title, value] of pi.events) {
      assert.doesNotMatch(title, /PRIVATE/);
      if (kind === "status") assert.doesNotMatch(value ?? "", /PRIVATE/);
    }
  }
});

test("narrow layouts show both actions or prevent drafting a hidden excerpt", async t => {
  await instance(t, [{ ...note, text: "漢".repeat(230) }]);
  const small = terminal({ choices: [0, 1], rows: 15, columns: 60 });
  await small.run();
  assert.equal(small.drafts.length, 1);
  assert.match(small.screens[1].join(""), /→ Put this excerpt in the editor/);
  const tiny = terminal({ choices: [0, 1], rows: 8, columns: 40 });
  await tiny.run();
  assert.match(tiny.screens[0].join(""), /Enlarge terminal/);
  assert.deepEqual(tiny.drafts, []);
});

test("cancel, default back and a new draft in progress all leave the editor alone", async t => {
  await instance(t);
  for (const choices of [[], [0], [0, 0], [0, 0, 0]]) {
    const pi = terminal({ choices });
    await pi.run();
    assert.deepEqual(pi.drafts, []);
  }
  const pi = terminal({ choices: [0, 1], editor: "Existing work" });
  await pi.run();
  assert.deepEqual(pi.drafts, []);
  assert.match(pi.events.at(-1)[1], /editor has text/);
});

test("the exact visible quote is bounded and escapes terminal control and Pi paste markers", async t => {
  const text = '!command\u001b[31m\r\n"\u202e[paste #1 1200 chars]\u0007' + "🌈".repeat(250);
  await instance(t, [{ ...note, text }]);
  const pi = terminal({ choices: [0, 1], columns: 600 });
  await pi.run();
  const quote = pi.drafts[0].split("\n")[1];
  assert.ok(pi.screens[0].join("").includes(quote));
  assert.equal([...JSON.parse(quote)].length, 240);
  assert.match(quote, /…"$/);
  assert.doesNotMatch(quote, /\[paste #|\[31m|\p{Cc}|\p{Cf}/u);
});

test("empty, invalid or overlong responses never become prompts or leak errors", async t => {
  const privateText = "sensitive excerpt";
  const replies = [
    JSON.stringify({ memories: [] }), "not JSON", "{}",
    JSON.stringify({ memories: [{ text: privateText }] }),
    JSON.stringify({ memories: [{ text: privateText.repeat(4000), score: 0.8 }] }),
    Buffer.from([0xff]),
  ];
  const count = replies.length;
  const port = await listen(t, (_, res) => {
    res.setHeader("Content-Type", "application/json");
    res.end(replies.shift());
  });
  usePort(t, port);
  for (let i = 0; i < count; i++) {
    const pi = terminal({ choices: [0, 1], input: "private query" });
    await pi.run();
    assert.deepEqual(pi.drafts, []);
    const log = JSON.stringify(pi.events);
    assert.match(log, i ? /Could not read/ : /No matches/);
    assert.doesNotMatch(log, /sensitive excerpt|private query|not JSON/);
  }
  assert.equal(replies.length, 0);
});

test("a redirect cannot replay the query elsewhere", async t => {
  const { requests, port } = await instance(t);
  const redirect = await listen(t, (_, res) => {
    res.writeHead(307, { Location: "http://127.0.0.1:" + port + "/add" }).end();
  });
  await assert.rejects(query(redirect, "test"));
  assert.deepEqual(requests, []);
});

test("the HTTP client ignores environment proxies even when Node enables them", async t => {
  const { port, requests } = await instance(t);
  let forwarded = false;
  const proxy = await listen(t, (_, res) => { forwarded = true; res.writeHead(502).end(); });
  await promisify(execFile)(process.execPath, [
    "--input-type=module", "-e",
    `import { query } from ${JSON.stringify(new URL("./extension.js", import.meta.url))}; await query(${port}, "test");`,
  ], { env: { NODE_USE_ENV_PROXY: "1", HTTP_PROXY: "http://127.0.0.1:" + proxy } });
  assert.equal(forwarded, false);
  assert.equal(requests.length, 1);
});

test("a stalled response body is bounded by the request deadline", async t => {
  const port = await listen(t, (_, res) => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.write("{");
  });
  await assert.rejects(query(port, "test", AbortSignal.timeout(100)), { name: "AbortError" });
});
