import { NextResponse, type NextRequest } from "next/server";
import { createServerClient, type CookieOptions } from "@supabase/ssr";
import { DEV_SESSION_COOKIE, parseDevSessionCookie } from "./lib/dev-session";

export async function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;

  const isStudentRoute = pathname.startsWith("/student");
  const isAdminRoute = pathname.startsWith("/admin");

  if (!isStudentRoute && !isAdminRoute) {
    return NextResponse.next();
  }

  let response = NextResponse.next({
    request: {
      headers: request.headers,
    },
  });

  let role: string | null = null;
  let isAuthenticated = false;

  const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  if (supabaseUrl && supabaseAnonKey) {
    const supabase = createServerClient(supabaseUrl, supabaseAnonKey, {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(
          cookiesToSet: Array<{
            name: string;
            value: string;
            options: CookieOptions;
          }>
        ) {
          cookiesToSet.forEach(({ name, value }) =>
            request.cookies.set(name, value)
          );
          response = NextResponse.next({
            request: {
              headers: request.headers,
            },
          });
          cookiesToSet.forEach(({ name, value, options }) =>
            response.cookies.set(name, value, options)
          );
        },
      },
    });

    const {
      data: { user },
    } = await supabase.auth.getUser();

    if (user) {
      isAuthenticated = true;
      role =
        (user.app_metadata?.role as string | undefined) ||
        (user.user_metadata?.role as string | undefined) ||
        "student";
    }
  }

  // Local dev session cookie fallback strictly gated on NEXT_PUBLIC_DEV_AUTH_MODE=true
  if (!isAuthenticated && process.env.NEXT_PUBLIC_DEV_AUTH_MODE === "true") {
    const devCookie = request.cookies.get(DEV_SESSION_COOKIE)?.value;
    const devUser = parseDevSessionCookie(devCookie);
    if (devUser) {
      isAuthenticated = true;
      role = devUser.role;
    }
  }

  if (!isAuthenticated) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  if (isAdminRoute && role !== "admin" && role !== "super_admin") {
    return NextResponse.redirect(new URL("/student/dashboard", request.url));
  }

  return response;
}

export const config = {
  matcher: ["/student/:path*", "/admin/:path*"],
};
