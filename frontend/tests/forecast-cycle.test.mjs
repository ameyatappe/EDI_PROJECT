import assert from "node:assert/strict";
import { test } from "node:test";
import { api, forCycle } from "../src/api.js";
import { forecastWindowStatus } from "../src/forecastTiming.js";

const demo = { init: "2025-11-01", mode: "replay" };
function row({ init = demo.init, lead = 1, city = "Guwahati", mode = "historical_replay" } = {}) {
  return { city, lead_day: lead, forecast_init_utc: `${init}T00:00:00Z`,
    forecast_rainfall_mm: 72.8, bust_probability: 0.5281, is_bust: true, probability_threshold: 0.2,
    risk_level: "BUST_FLAGGED", data_origin: { mode } };
}

test("dashboard, map, seven-day forecast and explanation all request the pinned cycle", async (t) => {
  const calls = [];
  t.mock.method(globalThis, "fetch", async (url) => {
    const parsed = new URL(url, "http://localhost");
    calls.push(parsed);
    const lead = Number(parsed.searchParams.get("lead_day") || 1);
    if (parsed.pathname.endsWith("/bust-map")) return Response.json({ features: [{ properties: row({ lead }) }] });
    if (parsed.pathname.includes("/forecast/")) return Response.json({ results: Array.from({ length: 7 }, (_, i) => row({ lead: i + 1 })) });
    if (parsed.pathname.includes("/explain/")) return Response.json({ prediction: row({ lead }) });
    return Response.json({ results: ["Guwahati", "Pune", "Mumbai", "Chennai", "Delhi"].map((city) => row({ city, lead })) });
  });
  const cycle = await api.resolveCycle("replay", demo.init);
  assert.deepEqual(cycle, demo);
  const client = forCycle(cycle);
  await Promise.all([client.dashboard(3), client.map(3), client.forecast("Guwahati"), client.explain("Guwahati", 3)]);
  assert.equal(calls.length, 5);
  for (const url of calls) {
    assert.equal(url.searchParams.get("init"), demo.init);
    assert.equal(url.searchParams.get("mode"), demo.mode);
  }
});

test("a late response with the other cycle is rejected across dashboard and navigation", async (t) => {
  const old = row({ init: "2025-10-15" });
  t.mock.method(globalThis, "fetch", async (url) => {
    if (url.includes("/bust-map")) return Response.json({ features: [{ properties: old }] });
    if (url.includes("/explain/")) return Response.json({ prediction: old });
    return Response.json({ results: [old] });
  });
  const client = forCycle(demo);
  for (const fetcher of [client.dashboard(1), client.forecast("Guwahati"), client.map(1), client.explain("Guwahati", 1)]) {
    await assert.rejects(fetcher, /different forecast cycle/);
  }
});

test("current resolves an older cached cycle once and pins downstream requests", async (t) => {
  const current = row({ init: "2026-12-07", mode: "current" });
  const mock = t.mock.method(globalThis, "fetch", async (url) => {
    const pinned = new URL(url, "http://localhost").searchParams.has("init");
    const data_origin = { mode: "current", delivery: pinned ? "cache" : "cache_fallback",
      freshness: pinned ? "recent" : "older_cycle" };
    return Response.json({ results: ["Guwahati", "Pune", "Mumbai", "Chennai", "Delhi"].map((city) => ({ ...current, city, data_origin })) });
  });
  const cycle = await api.resolveCycle("current", null);
  const dashboard = await forCycle(cycle).dashboard(1);
  assert.doesNotMatch(mock.mock.calls[0].arguments[0], /init=/);
  assert.match(mock.mock.calls[1].arguments[0], /init=2026-12-07/);
  assert.doesNotMatch(mock.mock.calls[1].arguments[0], /olderCycle/);
  assert(dashboard.results.every((row) => row.data_origin.freshness === "older_cycle"));
});

test("forecast validity advances independently of a recent retrieval", () => {
  const window = {
    accumulation_start_utc: "2026-12-09T00:00:00Z",
    accumulation_end_utc: "2026-12-10T00:00:00Z",
    forecast_window_status: "upcoming",
    data_origin: { retrieval_freshness: "recent" },
  };
  const start = Date.parse(window.accumulation_start_utc);
  const end = Date.parse(window.accumulation_end_utc);
  assert.equal(forecastWindowStatus(window, start - 1), "upcoming");
  assert.equal(forecastWindowStatus(window, start), "in_progress");
  assert.equal(forecastWindowStatus(window, end), "elapsed");
  assert.equal(forecastWindowStatus({ ...window, forecast_window_status: "elapsed" }, start), "elapsed");
});

test("missing predictions are reported explicitly without substitute rainfall or risk", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({ results: null }));
  const client = forCycle(demo);
  await assert.rejects(client.dashboard(1), /incomplete forecast list/);
  fetch.mock.mockImplementation(async () => Response.json({ results: [{ ...row(), forecast_rainfall_mm: null }] }));
  await assert.rejects(client.dashboard(1), /incomplete prediction/);
});
