import type { Metadata } from "next";
import { Geist } from "next/font/google";
import { Suspense } from "react";

import { Nav, UserProvider } from "@/components/user";

import "./globals.css";

const geist = Geist({ variable: "--font-sans", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "Horizon Events",
  description: "Event management and ticketing",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geist.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col">
        <UserProvider>
          <Nav />
          <main className="mx-auto w-full max-w-5xl flex-1 p-4">
            <Suspense fallback={<p>Loading…</p>}>{children}</Suspense>
          </main>
        </UserProvider>
      </body>
    </html>
  );
}
