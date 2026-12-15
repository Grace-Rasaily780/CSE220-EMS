import { NextResponse, type NextRequest } from "next/server";

const API = process.env.API_URL ?? "http://127.0.0.1:8000";

// Organizer and gate pages answer 403 to everyone else (FR-02). Django checks every API call as well.
export async function proxy(request: NextRequest) {
  const response = await fetch(`${API}/api/auth/me`, {
    headers: { cookie: request.headers.get("cookie") ?? "" },
    cache: "no-store",
  });
  const { user } = await response.json();
  if (!user) return NextResponse.redirect(new URL("/login", request.url));
  const gate = request.nextUrl.pathname === "/gate";
  if (gate && user.role === "gate_staff") return NextResponse.next();
  if (user.role !== "organizer") return new NextResponse("403 Forbidden", { status: 403 });
  if (user.organizer_status !== "approved") {
    return new NextResponse(`403 Forbidden: your organizer account is ${user.organizer_status}.`, { status: 403 });
  }
  return NextResponse.next();
}

export const config = { matcher: ["/organizer/:path*", "/gate"] };
