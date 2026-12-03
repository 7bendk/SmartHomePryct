import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import ts from "typescript";

const source = await readFile(new URL("../src/api.ts", import.meta.url), "utf8");
const { outputText } = ts.transpileModule(source, {
  compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2020 },
});
const { ApiError, requestJson } = await import(`data:text/javascript;base64,${Buffer.from(outputText).toString("base64")}`);

test("returns the response body for successful requests", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ state: 32 })));
  assert.deepEqual(await requestJson("/api/devices"), { state: 32 });
});

test("preserves the backend error instead of reporting a connection failure", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response(JSON.stringify({ detail: "Sensor no encontrado" }), { status: 404 }));
  await assert.rejects(requestJson("/api/devices/unknown/sensor"), (error) =>
    error instanceof ApiError && error.status === 404 && error.message === "Sensor no encontrado");
});

test("handles server errors without a JSON body", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("Internal server error", { status: 500 }));
  await assert.rejects(requestJson("/api/execute"), /HTTP 500/);
});

test("reports a network failure clearly", async (t) => {
  t.mock.method(globalThis, "fetch", async () => { throw new TypeError("Failed to fetch"); });
  await assert.rejects(requestJson("/api/devices"), /No se pudo conectar/);
});

test("preserves cancellation for obsolete requests", async (t) => {
  const controller = new AbortController();
  controller.abort();
  t.mock.method(globalThis, "fetch", async () => { throw controller.signal.reason; });
  await assert.rejects(requestJson("/api/history", { signal: controller.signal }), { name: "AbortError" });
});
