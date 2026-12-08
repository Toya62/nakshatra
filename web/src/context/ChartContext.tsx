"use client";

import React, { createContext, useContext, useState, useCallback, useEffect } from "react";
import { BirthDataInput, ChartData, getBirthKey } from "@/lib/types";
import { fetchChart } from "@/lib/api";
import { normalizeChartData } from "@/lib/chartData";
import { getRandomBirthData, NEUTRAL_SSR_BIRTH_DATA, isPersonalDob } from "@/lib/randomBirth";

interface ChartContextValue {
  birthData: BirthDataInput;
  chartData: ChartData | null;
  sampleChart: ChartData | null;
  loadingChart: boolean;
  chartError: string | null;
  setBirthData: React.Dispatch<React.SetStateAction<BirthDataInput>>;
  setChartData: React.Dispatch<React.SetStateAction<ChartData | null>>;
  calculateChart: (data: BirthDataInput) => Promise<ChartData | null>;
}

const ChartContext = createContext<ChartContextValue | null>(null);

export const ChartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [birthData, setBirthData] = useState<BirthDataInput>(NEUTRAL_SSR_BIRTH_DATA);
  const [chartData, setChartData] = useState<ChartData | null>(null);
  const [sampleChart, setSampleChart] = useState<ChartData | null>(null);
  const [loadingChart, setLoadingChart] = useState(false);
  const [chartError, setChartError] = useState<string | null>(null);

  const calculateChart = useCallback(
    async (data: BirthDataInput): Promise<ChartData | null> => {
      const oldKey = getBirthKey(birthData);
      const newKey = getBirthKey(data);
      if (oldKey !== newKey) {
        try {
          localStorage.removeItem("nakshatra_consultation_messages");
          localStorage.setItem("nakshatra_consult_chart_key", newKey);
        } catch {}
      }

      setBirthData(data);
      setLoadingChart(true);
      setChartError(null);
      try {
        const chart = await fetchChart(data);
        setChartData(chart);
        try {
          localStorage.setItem("nakshatra_birth_data", JSON.stringify(data));
          localStorage.setItem("nakshatra_chart_data", JSON.stringify(chart));
        } catch {}
        return chart;
      } catch (e: unknown) {
        setChartError((e as Error).message);
        return null;
      } finally {
        setLoadingChart(false);
      }
    },
    [birthData],
  );

  useEffect(() => {
    let activeBirth = getRandomBirthData();
    let hasValidSavedBirth = false;
    let hasCachedChart = false;
    try {
      const savedBirth = localStorage.getItem("nakshatra_birth_data");
      if (savedBirth) {
        const parsedBirth = JSON.parse(savedBirth);
        if (parsedBirth && parsedBirth.year && !isPersonalDob(parsedBirth)) {
          activeBirth = parsedBirth;
          hasValidSavedBirth = true;
          setBirthData(parsedBirth);
        } else {
          localStorage.removeItem("nakshatra_birth_data");
          localStorage.removeItem("nakshatra_chart_data");
          setBirthData(activeBirth);
        }
      } else {
        setBirthData(activeBirth);
      }

      const savedChart = localStorage.getItem("nakshatra_chart_data");
      if (savedChart && hasValidSavedBirth) {
        const parsedChart = JSON.parse(savedChart);
        if (parsedChart && parsedChart.planets) {
          setChartData(normalizeChartData(parsedChart));
          hasCachedChart = true;
        }
      }
    } catch {}

    if (hasCachedChart) return;

    if (hasValidSavedBirth) {
      setLoadingChart(true);
      setChartError(null);
      fetchChart(activeBirth)
        .then((chart) => {
          setChartData(chart);
          try {
            localStorage.setItem("nakshatra_birth_data", JSON.stringify(activeBirth));
            localStorage.setItem("nakshatra_chart_data", JSON.stringify(chart));
          } catch {}
        })
        .catch((e: unknown) => {
          setChartError((e as Error).message);
        })
        .finally(() => {
          setLoadingChart(false);
        });
    } else {
      // No saved chart: keep chartData null so the landing page renders,
      // and fetch a live D1 sample chart for the hero preview without saving it.
      fetchChart(activeBirth)
        .then((chart) => {
          setSampleChart(chart);
        })
        .catch(() => {});
    }
  }, []);

  return (
    <ChartContext.Provider
      value={{
        birthData,
        chartData,
        sampleChart,
        loadingChart,
        chartError,
        setBirthData,
        setChartData,
        calculateChart,
      }}
    >
      {children}
    </ChartContext.Provider>
  );
};

export function useChart(): ChartContextValue {
  const ctx = useContext(ChartContext);
  if (!ctx) {
    throw new Error("useChart must be used within a ChartProvider");
  }
  return ctx;
}
