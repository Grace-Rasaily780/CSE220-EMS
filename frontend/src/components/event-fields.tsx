"use client";

import { Field, Select } from "@/components/form";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { useLoad, type Category, type EmsEvent } from "@/lib/api";

/** ISO timestamp to the value a datetime-local input expects, in the browser's time zone. */
export const localInput = (iso?: string) => {
  if (!iso) return "";
  const d = new Date(iso);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
};

/** datetime-local values carry no time zone, so convert before sending. */
export function withIso(data: FormData, ...names: string[]) {
  for (const name of names) data.set(name, new Date(String(data.get(name))).toISOString());
  return data;
}

export function EventFields({ event }: { event?: EmsEvent }) {
  const { data: categories } = useLoad<Category[]>("categories");
  return (
    <>
      <Field label="Title" name="title" defaultValue={event?.title} />
      <div className="grid gap-1.5">
        <Label htmlFor="description">Description</Label>
        <Textarea id="description" name="description" required defaultValue={event?.description} />
      </div>
      {/* keyed so the default applies once categories arrive */}
      <Select key={categories?.length} label="Category" name="category" defaultValue={event?.category}>
        {categories?.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </Select>
      <Field label="Venue" name="venue" defaultValue={event?.venue} />
      <Field label="Starts" name="start_at" type="datetime-local" defaultValue={localInput(event?.start_at)} />
      <Field label="Ends" name="end_at" type="datetime-local" defaultValue={localInput(event?.end_at)} />
      <Field label="Total capacity" name="capacity" type="number" min={1} defaultValue={event?.capacity} />
      <Field label="Banner image (up to 2 MB)" name="banner" type="file" accept="image/*" required={false} />
    </>
  );
}

/** An empty file input would otherwise be sent as a blank upload. */
export function dropEmptyBanner(data: FormData) {
  const file = data.get("banner");
  if (file instanceof File && !file.size) data.delete("banner");
  return data;
}
