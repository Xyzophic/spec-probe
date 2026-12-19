import { env } from "cloudflare:workers";
import { progress } from "../../lib/first-check.mjs";
export const dynamic = "force-dynamic";
export function GET() { return progress(env.DB); }
