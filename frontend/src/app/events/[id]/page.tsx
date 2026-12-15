"use client";

import { useParams } from "next/navigation";

import { Buy, WaitlistButton } from "@/components/buy";
import { Badge } from "@/components/ui/badge";
import { price, useLoad, when, type EmsEvent } from "@/lib/api";

export default function EventPage() {
  const { id } = useParams<{ id: string }>();
  const { data: event, error } = useLoad<EmsEvent>(`events/${id}`, 10000); // live remaining counts
  if (error) return <p>This event is not available.</p>;
  if (!event) return <p>Loading…</p>;
  const soldOut = event.tiers.length > 0 && event.tiers.every((t) => t.remaining === 0);
  const onSale = (from: string, to: string) => new Date(from) <= new Date() && new Date() <= new Date(to);
  return (
    <article className="grid gap-4">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      {event.banner && <img src={event.banner} alt="" className="max-h-72 w-full rounded-lg object-cover" />}
      <h1 className="text-2xl font-semibold">{event.title}</h1>
      <p className="text-muted-foreground">
        {event.category_name} · {event.venue} · {when(event.start_at)} to {when(event.end_at)}
      </p>
      <p className="whitespace-pre-line">{event.description}</p>
      <h2 className="text-lg font-semibold">Tickets</h2>
      <ul className="grid gap-2">
        {event.tiers.map((tier) => (
          <li key={tier.id} className="flex flex-wrap items-center gap-3 rounded-lg border p-3">
            <strong>{tier.name}</strong>
            <span>{price(tier.price)}</span>
            <span className="ml-auto text-sm">
              {tier.remaining > 0 ? `${tier.remaining} left` : <Badge variant="destructive">Sold Out</Badge>}
            </span>
            <span className="w-full text-xs text-muted-foreground">
              On sale {when(tier.sales_start)} to {when(tier.sales_end)}
            </span>
            {tier.remaining > 0 && onSale(tier.sales_start, tier.sales_end) && <Buy eventId={event.id} tier={tier} />}
          </li>
        ))}
      </ul>
      {soldOut && <WaitlistButton eventId={event.id} />}
    </article>
  );
}
