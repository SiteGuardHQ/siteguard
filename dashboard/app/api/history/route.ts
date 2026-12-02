export const dynamic = "force-dynamic";
export async function GET() {
  try {
    const response = await fetch((process.env.SITEGUARD_API_URL || "http://127.0.0.1:8000") + "/api/v1/history?limit=100", {cache:"no-store",signal:AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error("Unavailable");
    return Response.json(await response.json(), {headers:{"Cache-Control":"no-store"}});
  } catch {
    return Response.json({error:"Monitoring API unavailable"}, {status:503});
  }
}
