import type { NextRequest } from "next/server";

import { proxy } from "@/lib/api";

// The Steam page runs in the browser, which cannot reach the API
async function handle(request: NextRequest, ctx: RouteContext<"/api/steam/[...path]">) {
  const { path } = await ctx.params;
  if (path.some((segment) => segment === "." || segment === "..")) {
    return Response.json({ detail: "Not Found" }, { status: 404 });
  }
  return proxy(`/steam/${path.map(encodeURIComponent).join("/")}${request.nextUrl.search}`, request);
}

export const GET = handle;
export const POST = handle;
export const PUT = handle;
