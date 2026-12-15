"use client";

import { localInput, withIso } from "@/components/event-fields";
import { ActionForm, Field } from "@/components/form";
import { api, price, useLoad, when } from "@/lib/api";

type Row = { name: string; sold: number; remaining: number; revenue: number; checked_in: number };
type Promo = { id: number; code: string; percent: number; expires_at: string; max_uses: number; used_count: number };

export function Report({ eventId }: { eventId: string }) {
  const path = `organizer/events/${eventId}/report`;
  const { data } = useLoad<{ tiers: Row[]; totals: Omit<Row, "name"> }>(path, 10000);
  if (!data) return null;
  return (
    <section className="grid gap-2">
      <h2 className="text-lg font-semibold">Sales and attendance</h2>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left">
              {["Tier", "Sold", "Remaining", "Revenue", "Checked in"].map((h) => <th key={h} className="p-2">{h}</th>)}
            </tr>
          </thead>
          <tbody>
            {[...data.tiers, { name: "Total", ...data.totals }].map((row, i) => (
              <tr key={i} className="border-b last:font-semibold">
                <td className="p-2">{row.name}</td>
                <td className="p-2">{row.sold}</td>
                <td className="p-2">{row.remaining}</td>
                <td className="p-2">{price(String(row.revenue))}</td>
                <td className="p-2">{row.checked_in}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <a href={`/api/${path}.csv`} className="justify-self-start text-sm underline">Export CSV</a>
    </section>
  );
}

export function Promos({ eventId, eventStart }: { eventId: string; eventStart: string }) {
  const path = `organizer/events/${eventId}/promos`;
  const { data: promos, reload } = useLoad<Promo[]>(path);
  return (
    <section className="grid content-start gap-3">
      <h2 className="text-lg font-semibold">Promo codes</h2>
      {promos?.map((p) => (
        <p key={p.id} className="rounded-lg border p-3 text-sm">
          <strong>{p.code}</strong> · {p.percent}% off · used {p.used_count} of {p.max_uses} · expires {when(p.expires_at)}
        </p>
      ))}
      <ActionForm
        submit="Add code"
        action={async (data, form) => {
          await api(path, "POST", Object.fromEntries(withIso(data, "expires_at")));
          form.reset();
          reload();
        }}
      >
        <Field label="Code" name="code" maxLength={30} />
        <Field label="Percent off" name="percent" type="number" min={1} max={100} />
        <Field label="Maximum uses" name="max_uses" type="number" min={1} />
        <Field label="Expires" name="expires_at" type="datetime-local" defaultValue={localInput(eventStart)} />
      </ActionForm>
    </section>
  );
}
