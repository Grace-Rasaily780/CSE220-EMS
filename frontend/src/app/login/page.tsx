"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { ActionForm, Field, Narrow } from "@/components/form";
import { useUser } from "@/components/user";
import { api } from "@/lib/api";

export default function Login() {
  const router = useRouter();
  const { reload } = useUser();
  return (
    <Narrow title="Log in">
      <ActionForm
        submit="Log in"
        action={async (data) => {
          await api("auth/login", "POST", Object.fromEntries(data));
          reload();
          router.push("/");
        }}
      >
        <Field label="Email" name="email" type="email" autoComplete="email" />
        <Field label="Password" name="password" type="password" autoComplete="current-password" />
      </ActionForm>
      <Link href="/forgot-password" className="text-sm underline">Forgot your password?</Link>
    </Narrow>
  );
}
