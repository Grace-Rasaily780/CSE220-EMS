"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { useUser } from "@/components/user";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, useLoad, type Hold, type Tier } from "@/lib/api";

const loginLink = (eventId: number) => `/login?next=/events/${eventId}`;

export function Buy({ eventId, tier }: { eventId: number; tier: Tier }) {
  const { user } = useUser();
  const router = useRouter();
  const [quantity, setQuantity] = useState(1);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (!user) return <Link href={loginLink(eventId)} className="text-sm underline">Log in to buy</Link>;

  async function hold(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { id } = await api<Hold>("holds", "POST", { tier: tier.id, quantity });
      router.push(`/checkout/${id}`);
    } catch (err) {
      setError((err as Error).message);
    }
    setBusy(false);
  }

  return (
    <form onSubmit={hold} className="flex flex-wrap items-center gap-2">
      <Input
        type="number" aria-label={`Number of ${tier.name} tickets`} className="w-20" required
        min={1} max={Math.min(10, tier.remaining)} value={quantity} onChange={(e) => setQuantity(Number(e.target.value))}
      />
      <Button type="submit" disabled={busy}>Get tickets</Button>
      {error && <p role="alert" className="w-full text-sm text-destructive">{error}</p>}
    </form>
  );
}

export function WaitlistButton({ eventId }: { eventId: number }) {
  const { user } = useUser();
  if (!user) return <Link href={loginLink(eventId)} className="underline">Log in to join the waitlist</Link>;
  return <Join eventId={eventId} />;
}

function Join({ eventId }: { eventId: number }) {
  const path = `events/${eventId}/waitlist`;
  const { data, reload } = useLoad<{ joined: boolean }>(path);
  if (data?.joined) return <p>You are on the waitlist. We will email you when a ticket is released.</p>;
  return <Button className="justify-self-start" onClick={() => api(path, "POST").then(reload, reload)}>Join waitlist</Button>;
}
