"use client";

import { useParams } from "next/navigation";
import { QRCodeSVG } from "qrcode.react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { api, price, useLoad, when, type Booking } from "@/lib/api";

export default function BookingPage() {
  const { id } = useParams<{ id: string }>();
  const { data: booking, error, reload } = useLoad<Booking>(`bookings/${id}`);
  const [problem, setProblem] = useState("");
  if (error) return <p role="alert">Booking not found.</p>;
  if (!booking) return <p>Loading…</p>;
  const eventCancelled = booking.event.status === "cancelled";

  async function cancel() {
    if (!confirm("Cancel this booking? Your tickets will stop working.")) return;
    setProblem("");
    try {
      await api(`bookings/${id}/cancel`, "POST");
      reload();
    } catch (e) {
      setProblem((e as Error).message);
    }
  }

  return (
    <div className="grid gap-4">
      <h1 className="text-2xl font-semibold">{booking.event.title}</h1>
      <p className="text-muted-foreground">
        {booking.event.venue} · {when(booking.event.start_at)} · {booking.tier} · {price(booking.total)} · {booking.reference}
      </p>
      {eventCancelled && <p role="alert" className="text-destructive">This event has been cancelled.</p>}
      {booking.status === "cancelled" && (
        <p>Booking cancelled.{booking.refund_status !== "none" && ` Refund ${booking.refund_status}.`}</p>
      )}
      {booking.status === "confirmed" && !eventCancelled && (
        <ul className="grid gap-4 sm:grid-cols-2 md:grid-cols-3">
          {booking.tickets.map((ticket, i) => (
            <li key={ticket.code} className="break-inside-avoid grid justify-items-center gap-2 rounded-lg border p-4 text-center">
              <strong>Ticket {i + 1}</strong>
              <QRCodeSVG value={ticket.code} size={180} marginSize={2} title={`QR code for ticket ${i + 1}`} />
              <code className="text-xs break-all">{ticket.code}</code>
              {ticket.checked_in_at && <span className="text-sm">Checked in {when(ticket.checked_in_at)}</span>}
            </li>
          ))}
        </ul>
      )}
      {booking.status === "confirmed" && !eventCancelled && (
        <Button variant="outline" className="justify-self-start print:hidden" onClick={() => window.print()}>
          Download e-tickets (save as PDF)
        </Button>
      )}
      {problem && <p role="alert" className="text-destructive">{problem}</p>}
      {booking.can_cancel ? (
        <Button variant="destructive" className="justify-self-start print:hidden" onClick={cancel}>
          {eventCancelled ? "Request refund" : "Cancel booking"}
        </Button>
      ) : (
        booking.status === "confirmed" && (
          <p className="text-sm text-muted-foreground print:hidden">Cancellation closes 48 hours before the event and after check-in.</p>
        )
      )}
    </div>
  );
}
