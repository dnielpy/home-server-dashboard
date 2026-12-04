import { forward } from "@/lib/api";

// The Steam page runs in the browser, which cannot reach the API
export async function GET() {
  return forward("/steam", "GET");
}
