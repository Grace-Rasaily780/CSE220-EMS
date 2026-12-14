"use client";

import Link from "next/link";

import { dropEmptyBanner, EventFields, withIso } from "@/components/event-fields";
import { ActionForm } from "@/components/form";
import { Badge } from "@/components/ui/badge";
import { api, useLoad, when, type EmsEvent } from "@/lib/api";

export default function Organizer() {
  const { data: events, error, reload } = useLoad<EmsEvent[]>("organizer/events");
  return (
    <div className="grid gap-8 md:grid-cols-2">
      <section className="grid content-start gap-3">
        <h1 className="text-2xl font-semibold">My events</h1>
        {error && <p role="alert" className="text-destructive">{error}</p>}
        {events?.length === 0 && <p>No events yet.</p>}
        {events?.map((event) => (
          <Link key={event.id} href={`/organizer/events/${event.id}`} className="flex items-center gap-3 rounded-lg border p-3">
            <span>
              <strong className="block">{event.title}</strong>
              <span className="text-sm text-muted-foreground">{when(event.start_at)}</span>
            </span>
            <Badge variant="secondary" className="ml-auto">{event.status}</Badge>
          </Link>
        ))}
      </section>
      <section className="grid content-start gap-3">
        <h2 className="text-lg font-semibold">New event</h2>
        <ActionForm
          submit="Save as draft"
          action={async (data, form) => {
            await api("organizer/events", "POST", dropEmptyBanner(withIso(data, "start_at", "end_at")));
            form.reset();
            reload();
            return "Draft saved. Add ticket tiers, then publish.";
          }}
        >
          <EventFields />
        </ActionForm>
      </section>
    </div>
  );
}
