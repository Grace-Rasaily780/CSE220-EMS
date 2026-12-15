"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { ActionForm, Field, Select } from "@/components/form";
import { Button } from "@/components/ui/button";
import { api, useLoad, when } from "@/lib/api";

type Result = { result: "valid" | "used" | "invalid"; tier?: string; attendee?: string; checked_in_at?: string };

const LOOK = {
  valid: ["Valid: let them in", "bg-green-700"],
  used: ["Already used", "bg-amber-700"],
  invalid: ["Invalid ticket", "bg-red-700"],
} as const;

export default function Gate() {
  const { data: events, error } = useLoad<{ id: number; title: string }[]>("gate/events");
  const [chosen, setChosen] = useState<number>();
  const [result, setResult] = useState<Result>();
  const [problem, setProblem] = useState("");
  const [camera, setCamera] = useState(false);
  const eventId = chosen ?? events?.[0]?.id;
  const last = useRef({ code: "", at: 0 });

  const check = useCallback(async (code: string) => {
    setProblem("");
    try {
      setResult(await api<Result>(`gate/events/${eventId}/check-in`, "POST", { code }));
    } catch (e) {
      setResult(undefined);
      setProblem((e as Error).message);
    }
  }, [eventId]);

  useEffect(() => {
    if (!camera) return;
    const started = import("html5-qrcode").then(async ({ Html5Qrcode }) => {
      const scanner = new Html5Qrcode("reader");
      await scanner.start({ facingMode: "environment" }, { fps: 10, qrbox: 240 }, (code) => {
        // the camera reports the same code many times a second
        if (code === last.current.code && Date.now() - last.current.at < 5000) return;
        last.current = { code, at: Date.now() };
        check(code);
      }, undefined);
      return scanner;
    });
    started.catch(() => {
      setProblem("Camera not available. Type the ticket ID instead.");
      setCamera(false);
    });
    return () => {
      started.then((scanner) => scanner.stop()).catch(() => {});
    };
  }, [camera, check]);

  if (error) return <p role="alert">Only gate staff and approved organizers can check tickets in.</p>;
  if (events?.length === 0) return <p>No events are assigned to you.</p>;
  return (
    <div className="mx-auto grid w-full max-w-sm gap-4">
      <h1 className="text-2xl font-semibold">Gate check-in</h1>
      <Select label="Event" name="event" value={eventId ?? ""} onChange={(e) => { setChosen(Number(e.target.value)); setResult(undefined); }}>
        {events?.map((event) => <option key={event.id} value={event.id}>{event.title}</option>)}
      </Select>
      <div role="status">
        {result && (
          <div className={`rounded-lg p-6 text-center text-white ${LOOK[result.result][1]}`}>
            <p className="text-2xl font-bold">{LOOK[result.result][0]}</p>
            {result.attendee !== undefined && <p>{result.attendee} · {result.tier}</p>}
            {result.result === "used" && result.checked_in_at && <p>Entered {when(result.checked_in_at)}</p>}
          </div>
        )}
      </div>
      {problem && <p role="alert" className="text-destructive">{problem}</p>}
      <Button variant="outline" onClick={() => setCamera((on) => !on)}>{camera ? "Stop camera" : "Scan with camera"}</Button>
      <div id="reader" />
      <ActionForm
        submit="Check in"
        action={async (data, form) => {
          await check(String(data.get("code")));
          form.reset();
        }}
      >
        <Field label="Ticket ID" name="code" autoComplete="off" />
      </ActionForm>
    </div>
  );
}
