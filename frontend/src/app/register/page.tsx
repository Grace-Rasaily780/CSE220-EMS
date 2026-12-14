"use client";

import { ActionForm, Field, Narrow, Select } from "@/components/form";
import { api } from "@/lib/api";

export default function Register() {
  return (
    <Narrow title="Create account">
      <ActionForm
        submit="Register"
        action={async (data, form) => {
          const { detail } = await api("auth/register", "POST", Object.fromEntries(data));
          form.reset();
          return detail;
        }}
      >
        <Field label="Name" name="name" autoComplete="name" />
        <Field label="Email" name="email" type="email" autoComplete="email" />
        <Field label="Password" name="password" type="password" autoComplete="new-password" minLength={8} />
        <Select label="I want to" name="role">
          <option value="attendee">Attend events</option>
          <option value="organizer">Organize events (needs admin approval)</option>
        </Select>
      </ActionForm>
    </Narrow>
  );
}
