/**
 * Route protection middleware.
 */

import { NextRequest, NextResponse } from "next/server";

const publicRoutes = ["/", "/login", "/register"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const token =
    request.cookies.get("access_token")?.value ?? request.cookies.get("token")?.value;
  const isPublic = publicRoutes.includes(pathname);
  const isDashboard = pathname.startsWith("/dashboard");
  const isDev = process.env.NODE_ENV !== "production";

  if (isDashboard && !token) {
    // In local dev we allow dashboard shell rendering and let client auth handle redirect.
    if (isDev) {
      return NextResponse.next();
    }
    return NextResponse.redirect(new URL("/login", request.url));
  }

  if ((pathname === "/login" || pathname === "/register") && token) {
    return NextResponse.redirect(new URL("/dashboard", request.url));
  }

  if (isPublic || pathname.startsWith("/api")) {
    return NextResponse.next();
  }

  return NextResponse.next();
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico).*)"],
};
