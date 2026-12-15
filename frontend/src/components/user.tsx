"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { createContext, useContext } from "react";

import { Button } from "@/components/ui/button";
import { api, useLoad, type User } from "@/lib/api";

const UserContext = createContext<{ user?: User | null; reload: () => void }>({ reload: () => {} });
export const useUser = () => useContext(UserContext);

export function UserProvider({ children }: { children: React.ReactNode }) {
  const { data, reload } = useLoad<{ user: User | null }>("auth/me");
  return <UserContext value={{ user: data?.user, reload }}>{children}</UserContext>;
}

export function Nav() {
  const { user, reload } = useUser();
  const router = useRouter();
  async function logout() {
    await api("auth/logout", "POST");
    reload();
    router.push("/");
  }
  return (
    <header className="border-b print:hidden">
      <nav className="mx-auto flex max-w-5xl flex-wrap items-center gap-4 p-4 text-sm">
        <Link href="/" className="text-base font-semibold">Horizon Events</Link>
        {/* Plain link: the route guard must run on a full request. */}
        {user?.role === "organizer" && <a href="/organizer">My events</a>}
        {(user?.role === "gate_staff" || user?.organizer_status === "approved") && <a href="/gate">Check-in</a>}
        {user && <Link href="/bookings">My bookings</Link>}
        <span className="ml-auto" />
        {user ? (
          <>
            <span className="text-muted-foreground">{user.name || user.email}</span>
            <Button variant="outline" size="sm" onClick={logout}>Log out</Button>
          </>
        ) : (
          <>
            <Link href="/login">Log in</Link>
            <Link href="/register">Register</Link>
          </>
        )}
      </nav>
    </header>
  );
}
