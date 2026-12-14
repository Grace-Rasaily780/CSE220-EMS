"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";

import { ActionForm, Narrow } from "@/components/form";
import { api } from "@/lib/api";

// A button, not automatic: mail scanners that open links must not use up the token.
export default function Verify() {
  const params = useSearchParams();
  return (
    <Narrow title="Verify your email">
      <ActionForm
        submit="Activate my account"
        action={async () => (await api("auth/verify", "POST", Object.fromEntries(params))).detail}
      >
        {null}
      </ActionForm>
      <Link href="/login" className="text-sm underline">Go to log in</Link>
    </Narrow>
  );
}
