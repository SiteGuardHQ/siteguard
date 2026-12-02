import { timingSafeEqual, createHash } from "node:crypto";
export const dynamic = "force-dynamic";
const digest=(s:string)=>createHash("sha256").update(s).digest();
export async function GET(request:Request) {
 const password=process.env.SITEGUARD_OWNER_PASSWORD||"";
 const token=process.env.SITEGUARD_API_TOKEN||"";
 if(password.length<20||token.length<32) return Response.json({error:"Authentication not configured"},{status:503});
 const expected="Basic "+Buffer.from("owner:"+password).toString("base64");
 if(!timingSafeEqual(digest(request.headers.get("authorization")||""),digest(expected))) return Response.json({error:"Unauthorized"},{status:401,headers:{"WWW-Authenticate":'Basic realm="SiteGuard", charset="UTF-8"',"Cache-Control":"no-store"}});
 try {
 const response=await fetch((process.env.SITEGUARD_API_URL||"http://127.0.0.1:8000")+"/api/v1/history?limit=100",{cache:"no-store",signal:AbortSignal.timeout(5000),headers:{Authorization:"Bearer "+token}});
 if(!response.ok) throw new Error("Unavailable");
 return Response.json(await response.json(),{headers:{"Cache-Control":"no-store"}});
 } catch {return Response.json({error:"Monitoring API unavailable"},{status:503});}
}
