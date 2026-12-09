// The test drive's stand-in server (site/testdrive.js).
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import vm from "node:vm";

const load = (name) => {
  const window = {};
  vm.runInNewContext(readFileSync(new URL(`../../site/${name}`, import.meta.url), "utf8"), { window, setTimeout });
  return window;
};
const { SR_PRACTICE: practice } = load("testdrive.js");
const films = load("catalog.js").CATALOG;

const checkDigitOk = (code) => {
  const d = [...code].map(Number), check = d.pop();
  const total = d.reverse().reduce((s, n, i) => s + n * (i % 2 === 0 ? 3 : 1), 0);
  return (10 - (total % 10)) % 10 === check;
};

test("example barcodes pass the page's checks and aren't on the shelf", () => {
  for (const code of practice.codes) {
    assert.ok(/^2\d{11}$/.test(code) && checkDigitOk(code), code);
    assert.ok(!films.some((f) => f.upc === code), code);
  }
});

test("two discs are recognised, one is added by title", async () => {
  const api = practice.server(films, 0);
  const found = [];
  for (const upc of practice.codes) found.push((await api("/api/lookup", { upc })).candidates.length);
  assert.deepEqual(found, [1, 1, 0]);
  const hits = await api("/api/search", { title: practice.titleHint });
  assert.equal(hits.candidates[0].title, practice.titleHint);
});

test("adding and removing stay in memory", async () => {
  const api = practice.server(films, 0);
  await api("/api/add", { upc: practice.codes[0], title: "Charade", year: 1963 });
  assert.equal((await api("/api/status")).own.length, 1);
  assert.equal((await api("/api/remove", { upc: practice.codes[0] })).removed.title, "Charade");
  assert.equal((await api("/api/status")).own.length, 0);
});

test("a real barcode gets a plain explanation", async () => {
  await assert.rejects(practice.server(films, 0)("/api/lookup", { upc: "012345678905" }), /app does/);
});
