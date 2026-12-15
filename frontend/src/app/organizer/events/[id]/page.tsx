"use client";

import { useParams } from "next/navigation";
import { useState } from "react";

import { dropEmptyBanner, EventFields, localInput, withIso } from "@/components/event-fields";
import { ActionForm, Field } from "@/components/form";
import { Promos, Report } from "@/components/sales";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { api, price, useLoad, when, type EmsEvent } from "@/lib/api";

export default function ManageEvent() {
  const { id } = useParams<{ id: string }>();
  const path = `organizer/events/${id}`;
  const { data: event, error, reload } = useLoad<EmsEvent>(path);
  const [problem, setProblem] = useState("");
  if (error) return <p role="alert">{error}</p>;
  if (!event) return <p>Loading…</p>;
  const open = event.status === "draft" || event.status === "published";

  async function run(url: string, method: string) {
    setProblem("");
    try {
      await api(url, method);
      reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-2xl font-semibold">{event.title}</h1>
        <Badge variant="secondary">{event.status}</Badge>
        <span className="ml-auto" />
        {event.status === "draft" && <Button onClick={() => run(`${path}/publish`, "POST")}>Publish</Button>}
        {open && (
          <Button variant="destructive" onClick={() => confirm("Cancel this event? This cannot be undone.") && run(`${path}/cancel`, "POST")}>
            Cancel event
          </Button>
        )}
      </div>
      {problem && <p role="alert" className="text-destructive">{problem}</p>}
      {event.status !== "draft" && <Report eventId={id} />}
      <div className="grid gap-8 md:grid-cols-2">
        {open && (
          <section className="grid content-start gap-3">
            <h2 className="text-lg font-semibold">Details</h2>
            <ActionForm
              submit="Save changes"
              action={async (data) => {
                await api(path, "PATCH", dropEmptyBanner(withIso(data, "start_at", "end_at")));
                reload();
                return "Saved.";
              }}
            >
              <EventFields event={event} />
            </ActionForm>
          </section>
        )}
        <section className="grid content-start gap-3">
          <h2 className="text-lg font-semibold">Ticket tiers</h2>
          {event.tiers.map((tier) => (
            <div key={tier.id} className="flex items-center gap-3 rounded-lg border p-3 text-sm">
              <span>
                <strong className="block">{tier.name} · {price(tier.price)}</strong>
                {tier.quantity} tickets, on sale {when(tier.sales_start)} to {when(tier.sales_end)}
              </span>
              {open && (
                <Button variant="outline" size="sm" className="ml-auto" onClick={() => run(`organizer/tiers/${tier.id}`, "DELETE")}>
                  Remove
                </Button>
              )}
            </div>
          ))}
          {open && (
            <ActionForm
              submit="Add tier"
              action={async (data, form) => {
                await api(`${path}/tiers`, "POST", Object.fromEntries(withIso(data, "sales_start", "sales_end")));
                form.reset();
                reload();
              }}
            >
              <Field label="Tier name" name="name" placeholder="Early Bird, General, VIP" />
              <Field label="Price (0 = free)" name="price" type="number" min={0} step="0.01" />
              <Field label="Quantity" name="quantity" type="number" min={1} />
              <Field label="Sales start" name="sales_start" type="datetime-local" />
              <Field label="Sales end" name="sales_end" type="datetime-local" defaultValue={localInput(event.start_at)} />
            </ActionForm>
          )}
        </section>
        {open && <Promos eventId={id} eventStart={event.start_at} />}
      </div>
    </div>
  );
}
