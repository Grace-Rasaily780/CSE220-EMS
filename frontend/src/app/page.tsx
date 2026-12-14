"use client";

import Link from "next/link";
import { useState } from "react";

import { Field, Select } from "@/components/form";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { price, useLoad, when, type Category, type EmsEvent } from "@/lib/api";

export default function Home() {
  const [query, setQuery] = useState("");
  const { data: events, error } = useLoad<EmsEvent[]>(`events?${query}`);
  const { data: categories } = useLoad<Category[]>("categories");

  function search(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const entries = [...new FormData(e.currentTarget)].filter(([, v]) => v) as [string, string][];
    setQuery(new URLSearchParams(entries).toString());
  }

  return (
    <div className="grid gap-6">
      <h1 className="text-2xl font-semibold">Upcoming events</h1>
      <form onSubmit={search} className="grid items-end gap-3 sm:grid-cols-3 lg:grid-cols-4">
        <Field label="Title or venue" name="q" required={false} />
        <Select label="Category" name="category">
          <option value="">All</option>
          {categories?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
        <Field label="From" name="date_from" type="date" required={false} />
        <Field label="To" name="date_to" type="date" required={false} />
        <Field label="Min price" name="price_min" type="number" min={0} required={false} />
        <Field label="Max price (0 = free)" name="price_max" type="number" min={0} required={false} />
        <Button type="submit">Search</Button>
      </form>
      {error && <p role="alert" className="text-destructive">{error}</p>}
      {events?.length === 0 && <p>No events match your search.</p>}
      <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {events?.map((event) => (
          <li key={event.id}>
            <Link href={`/events/${event.id}`}>
              <Card className="h-full">
                <CardHeader><CardTitle>{event.title}</CardTitle></CardHeader>
                <CardContent className="grid gap-1 text-sm text-muted-foreground">
                  <span>{event.category_name} · {event.venue}</span>
                  <span>{when(event.start_at)}</span>
                  {event.tiers[0] && <span className="text-foreground">From {price(event.tiers[0].price)}</span>}
                </CardContent>
              </Card>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}
