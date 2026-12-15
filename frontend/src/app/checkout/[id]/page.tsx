"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { ActionForm, Field, Narrow, Select } from "@/components/form";
import { api, price, useLoad, when, type Hold } from "@/lib/api";

export default function Checkout() {
  const { id } = useParams<{ id: string }>();
  const { data: hold, error, reload } = useLoad<Hold>(`holds/${id}`);
  if (error) return <p>This checkout is no longer available. <Link href="/" className="underline">Back to events</Link></p>;
  if (!hold) return <p>Loading…</p>;
  return <Pay hold={hold} reload={reload} />;
}

function Pay({ hold, reload }: { hold: Hold; reload: () => void }) {
  const router = useRouter();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  const left = Math.max(0, Math.floor((new Date(hold.expires_at).getTime() - now) / 1000));
  const free = Number(hold.total) === 0;

  if (!left) {
    return (
      <Narrow title="Hold expired">
        <p>Your tickets were released.</p>
        <Link href={`/events/${hold.event.id}`} className="underline">Select tickets again</Link>
      </Narrow>
    );
  }
  return (
    <Narrow title="Checkout">
      <p aria-live="off" className="rounded-lg border p-3 text-center">
        Tickets held for <strong>{Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}</strong>
      </p>
      <div className="text-sm">
        <strong className="block">{hold.event.title}</strong>
        {hold.event.venue} · {when(hold.event.start_at)}
        <br />
        {hold.quantity} × {hold.tier}
      </div>
      <ActionForm
        submit="Apply code"
        action={async (data) => {
          await api(`holds/${hold.id}/promo`, "POST", { code: data.get("code") });
          reload();
        }}
      >
        <Field label="Promo code (leave empty to remove)" name="code" required={false} defaultValue={hold.promo ?? ""} />
      </ActionForm>
      <p className="text-lg">
        {hold.promo && <s className="mr-2 text-muted-foreground">{price(hold.subtotal)}</s>}
        <strong>Total: {price(hold.total)}</strong>
      </p>
      <ActionForm
        submit={free ? "Confirm booking" : "Pay now"}
        action={async (data) => {
          const booking = await api<{ id: number }>(`holds/${hold.id}/pay`, "POST", Object.fromEntries(data));
          router.push(`/bookings/${booking.id}`);
        }}
      >
        {!free && (
          <>
            <Select label="Pay with" name="method">
              <option value="card">Card</option>
              <option value="wallet">Digital wallet</option>
            </Select>
            <Field label="Card number (16 digits) or wallet number (10 digits)" name="account" inputMode="numeric" autoComplete="off" />
            <p className="text-xs text-muted-foreground">Simulated payment. A number ending 0002 is declined.</p>
          </>
        )}
      </ActionForm>
    </Narrow>
  );
}
