"use client";

import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { price, useLoad, when, type Booking } from "@/lib/api";

export default function Bookings() {
  const { data: bookings, error } = useLoad<Booking[]>("bookings");
  return (
    <div className="grid gap-3">
      <h1 className="text-2xl font-semibold">My bookings</h1>
      {error && <p role="alert">Log in to see your bookings. <Link href="/login?next=/bookings" className="underline">Log in</Link></p>}
      {bookings?.length === 0 && <p>No bookings yet.</p>}
      {bookings?.map((b) => (
        <Link key={b.id} href={`/bookings/${b.id}`} className="flex flex-wrap items-center gap-3 rounded-lg border p-3">
          <span>
            <strong className="block">{b.event.title}</strong>
            <span className="text-sm text-muted-foreground">
              {when(b.event.start_at)} · {b.tickets.length} × {b.tier} · {price(b.total)} · {b.reference}
            </span>
          </span>
          <Badge variant="secondary" className="ml-auto">
            {b.event.status === "cancelled" && b.status === "confirmed" ? "event cancelled" : b.status}
          </Badge>
        </Link>
      ))}
    </div>
  );
}
