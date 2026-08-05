import { NextResponse } from "next/server";
import { createClient } from "@/lib/supabase/server";

export async function GET(request: Request) {
  const { searchParams, origin } = new URL(request.url);
  const code = searchParams.get("code");
  const next = searchParams.get("next") || "/student/dashboard";

  if (!code) {
    return NextResponse.redirect(`${origin}/login?error=Missing+authentication+code`);
  }

  const supabase = await createClient();
  if (!supabase) {
    return NextResponse.redirect(`${origin}/login?error=Auth+provider+not+configured`);
  }

  const { data, error } = await supabase.auth.exchangeCodeForSession(code);

  if (error || !data.user) {
    return NextResponse.redirect(
      `${origin}/login?error=${encodeURIComponent(error?.message || "Authentication failed")}`
    );
  }

  const role =
    (data.user.app_metadata?.role as string | undefined) ||
    (data.user.user_metadata?.role as string | undefined) ||
    "student";

  const email = (data.user.email || "").toLowerCase();
  const allowedDomains = (
    process.env.NEXT_PUBLIC_ALLOWED_STUDENT_DOMAINS ||
    "ms.sab.ac.lk,std.foc.sab.ac.lk"
  )
    .split(",")
    .map((d) => d.trim().toLowerCase())
    .filter(Boolean);

  if (role === "student" && email) {
    const domain = email.split("@")[1];
    if (!domain || !allowedDomains.includes(domain)) {
      await supabase.auth.signOut();
      return NextResponse.redirect(
        `${origin}/login?error=${encodeURIComponent("Please sign in with an authorized @ms.sab.ac.lk or @std.foc.sab.ac.lk address.")}`
      );
    }
  }

  if (role === "admin" || role === "super_admin") {
    return NextResponse.redirect(`${origin}/admin/dashboard`);
  }

  const hasBoundIndex = Boolean(
    data.user.app_metadata?.index_number || data.user.user_metadata?.index_number
  );

  if (!hasBoundIndex) {
    return NextResponse.redirect(`${origin}/claim`);
  }

  return NextResponse.redirect(`${origin}${next}`);
}
