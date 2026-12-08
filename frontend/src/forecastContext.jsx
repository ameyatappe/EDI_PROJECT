import React, { createContext, useContext } from "react";
import { useResource } from "./components/ForecastUI";
import { forCycle } from "./api";

export const DEMO_INIT = "2025-11-01";
export const ForecastContext = createContext(null);

export function useForecastSelection() {
  return useContext(ForecastContext);
}

export function useForecastResource(key, load) {
  const { cycle } = useForecastSelection();
  return useResource(cycle.data && key ?
    `${cycle.data.mode}/${cycle.data.init}/${cycle.data.olderCycle ? "older" : "selected"}/${key}` : null,
    (signal) => load(forCycle(cycle.data), signal));
}
