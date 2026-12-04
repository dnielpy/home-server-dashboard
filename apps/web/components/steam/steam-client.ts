"use client";

import { useEffect, useState } from "react";

export class SteamRequestError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function detail(body: unknown, status: number): string {
  const value = (body as { detail?: unknown } | null)?.detail;
  if (typeof value === "string") return value;
  if (Array.isArray(value) && typeof value[0]?.msg === "string") return value[0].msg;
  return `The dashboard answered ${status}`;
}

/** Calls the Steam cache in the API through the web app's /api/steam. Throws SteamRequestError, with status 0 when the
 * web app itself could not be reached. */
export async function callSteam<T>(
  path: string,
  method: "GET" | "POST" | "PUT" = "GET",
  signal?: AbortSignal,
  body?: unknown,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path ? `/api/steam/${path}` : "/api/steam", {
      method,
      cache: "no-store",
      signal,
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch (error) {
    if (signal?.aborted) throw error;
    throw new SteamRequestError(0, "Could not reach the dashboard");
  }
  if (response.status === 204 || response.status === 202) return undefined as T;
  const json = await response.json().catch(() => null);
  if (!response.ok) throw new SteamRequestError(response.status, detail(json, response.status));
  return json as T;
}

export function errorMessage(error: unknown): string {
  return error instanceof SteamRequestError ? error.message : "Something went wrong";
}

export type Polled<T> = { data: T | null; error: string | null; status: number | null };

/** Reads `path` now and every `intervalMs` (or `intervalMs(data)`), again whenever `key` changes. */
export function usePolled<T>(
  path: string,
  intervalMs: number | ((data: T | null) => number),
  key: unknown = null,
): Polled<T> {
  const [state, setState] = useState<Polled<T>>({ data: null, error: null, status: null });

  useEffect(() => {
    const controller = new AbortController();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let last: T | null = null;

    async function poll() {
      try {
        last = await callSteam<T>(path, "GET", controller.signal);
        setState({ data: last, error: null, status: 200 });
      } catch (err) {
        if (controller.signal.aborted) return;
        const status = err instanceof SteamRequestError ? err.status : null;
        setState((current) => ({ data: current.data, error: errorMessage(err), status }));
      }
      if (!controller.signal.aborted) {
        timer = setTimeout(poll, typeof intervalMs === "function" ? intervalMs(last) : intervalMs);
      }
    }

    poll();
    return () => {
      controller.abort();
      clearTimeout(timer);
    };
    // intervalMs is a constant or a pure function of the data
  }, [path, key]); // eslint-disable-line react-hooks/exhaustive-deps

  return state;
}
