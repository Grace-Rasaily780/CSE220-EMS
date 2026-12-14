"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

export function Field({ label, name, ...props }: React.ComponentProps<typeof Input> & { label: string; name: string }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={name}>{label}</Label>
      <Input id={name} name={name} required {...props} />
    </div>
  );
}

export function Select({ label, name, children, ...props }: React.ComponentProps<"select"> & { label: string; name: string }) {
  return (
    <div className="grid gap-1.5">
      <Label htmlFor={name}>{label}</Label>
      <select id={name} name={name} className="h-8 rounded-lg border bg-background px-2 text-sm" {...props}>
        {children}
      </select>
    </div>
  );
}

/** A form that shows the server's error or success message. */
export function ActionForm({
  action, submit, children, className = "grid gap-4",
}: {
  action: (data: FormData, form: HTMLFormElement) => Promise<string | void>;
  submit: string;
  children: React.ReactNode;
  className?: string;
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ ok: boolean; text: string }>();
  async function onSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    setBusy(true);
    setResult(undefined);
    try {
      const text = await action(new FormData(form), form);
      if (text) setResult({ ok: true, text });
    } catch (error) {
      setResult({ ok: false, text: (error as Error).message });
    }
    setBusy(false);
  }
  return (
    <form onSubmit={onSubmit} className={className}>
      {children}
      {result && (
        <p role="alert" className={result.ok ? "text-sm text-green-700" : "text-sm text-destructive"}>{result.text}</p>
      )}
      <Button type="submit" disabled={busy}>{submit}</Button>
    </form>
  );
}

export function Narrow({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto grid w-full max-w-sm gap-4">
      <h1 className="text-2xl font-semibold">{title}</h1>
      {children}
    </div>
  );
}
