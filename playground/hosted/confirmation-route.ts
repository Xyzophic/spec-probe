import { env } from "cloudflare:workers";
import { handle } from "../../../lib/first-check.mjs";
export const dynamic = "force-dynamic";
export function GET(request: Request) { return handle(request, env.DB); }
export function POST(request: Request) { return handle(request, env.DB); }
