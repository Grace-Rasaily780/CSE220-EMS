"use client";

import { ActionForm, Field, Narrow } from "@/components/form";
import { api } from "@/lib/api";

export default function ForgotPassword() {
  return (
    <Narrow title="Forgot password">
      <ActionForm
        submit="Send reset link"
        action={async (data) => (await api("auth/password-reset", "POST", Object.fromEntries(data))).detail}
      >
        <Field label="Email" name="email" type="email" autoComplete="email" />
      </ActionForm>
    </Narrow>
  );
}
