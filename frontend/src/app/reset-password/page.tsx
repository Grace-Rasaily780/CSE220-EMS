"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { ActionForm, Field, Narrow } from "@/components/form";
import { api } from "@/lib/api";

export default function ResetPassword() {
  const params = useSearchParams();
  return (
    <Narrow title="Set a new password">
      <ActionForm
        submit="Update password"
        action={async (data) =>
          (await api("auth/password-reset/confirm", "POST", { ...Object.fromEntries(params), ...Object.fromEntries(data) })).detail
        }
      >
        <Field label="New password" name="password" type="password" autoComplete="new-password" minLength={8} />
      </ActionForm>
      <Link href="/login" className="text-sm underline">Go to log in</Link>
    </Narrow>
  );
}
