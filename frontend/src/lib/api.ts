"use client";

import { useCallback, useEffect, useState } from "react";

export type User = { id: number; email: string; name: string; role: string; organizer_status: string };
export type Category = { id: number; name: string };
export type Tier = {
  id: number; name: string; price: string; quantity: number; remaining: number;
  sales_start: string; sales_end: string;
};
export type EmsEvent = {
  id: number; title: string; description: string; category: number; category_name: string; venue: string;
  start_at: string; end_at: string; banner: string | null; capacity: number; status: string; tiers: Tier[];
};

const csrf = () => document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1];

function message(data: unknown): string {
  if (Array.isArray(data)) return data.map(message).join(" ");
  if (data && typeof data === "object") {
    return Object.entries(data)
      .map(([key, value]) => (["detail", "non_field_errors"].includes(key) ? message(value) : `${key}: ${message(value)}`))
      .join(" ");
  }
  return String(data);
}

export async function api<T = { detail?: string }>(path: string, method = "GET", body?: object): Promise<T> {
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    if (!csrf()) await fetch("/api/auth/me"); // sets the CSRF cookie
    headers["X-CSRFToken"] = csrf() ?? "";
    if (body && !(body instanceof FormData)) headers["Content-Type"] = "application/json";
  }
  const response = await fetch(`/api/${path}`, {
    method,
    headers,
    body: body instanceof FormData ? body : body && JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => ({ detail: "Something went wrong. Try again." }));
  if (!response.ok) throw new Error(message(data));
  return data;
}

/** GET a path; re-fetch every `interval` ms when given (live counts). */
export function useLoad<T>(path: string, interval?: number) {
  const [state, setState] = useState<{ data?: T; error?: string }>({});
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let current = true;
    const load = () =>
      api<T>(path).then(
        (data) => current && setState({ data }),
        (e: Error) => current && setState({ error: e.message }),
      );
    load();
    const timer = interval ? setInterval(load, interval) : undefined;
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [path, interval, version]);
  const reload = useCallback(() => setVersion((v) => v + 1), []);
  return { ...state, reload };
}

export const when = (iso: string) => new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
export const price = (value: string) => (Number(value) === 0 ? "Free" : `Rs. ${Number(value).toLocaleString()}`);

export type Hold = {
  id: number; event: { id: number; title: string; venue: string; start_at: string };
  tier: string; quantity: number; expires_at: string; promo: string | null; subtotal: string; total: string;
};
export type Booking = {
  id: number; reference: string; tier: string; total: string; status: string; refund_status: string; can_cancel: boolean;
  created_at: string; event: { id: number; title: string; venue: string; start_at: string; status: string };
  tickets: { code: string; cancelled: boolean; checked_in_at: string | null }[];
};
