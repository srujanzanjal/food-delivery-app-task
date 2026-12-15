import { NextResponse, type NextRequest } from "next/server";

/**
 * Gives every visitor a device id, which is what a guest cart is keyed by.
 * Login is only needed at checkout, so browsing and adding to cart must work
 * before there is a user.
 */
export function middleware(request: NextRequest) {
  const existing = request.cookies.get("fd_device")?.value;
  const response = NextResponse.next();

  if (!existing) {
    response.cookies.set("fd_device", crypto.randomUUID(), {
      path: "/",
      maxAge: 60 * 60 * 24 * 365,
      sameSite: "lax",
    });
  }

  return response;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|images|icon.svg|favicon.ico).*)"],
};
