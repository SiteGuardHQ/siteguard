export const dynamic = "force-dynamic";
type Context = {params: Promise<{action:string}>};
async function proxy(request:Request, context:Context){
 const {action}=await context.params;
 const allowed=request.method==="GET"?["history","sites"]:["login","register","logout","sites"];
 const headers=new Headers({"Cache-Control":"no-store"});
 if(!allowed.includes(action))return Response.json({error:"Not found"},{status:404,headers});
 const origin=request.headers.get("origin");
 if(request.method==="POST" && (!origin || origin!==process.env.SITEGUARD_CUSTOMER_ORIGIN))return Response.json({error:"Invalid origin"},{status:403,headers});
 const upstream=new Headers();
 if(origin)upstream.set("Origin",origin);
 const cookie=request.headers.get("cookie")?.split(";").map(s=>s.trim()).find(s=>/^__Host-siteguard=[A-Za-z0-9_-]{43}$/.test(s));
 if(cookie)upstream.set("Cookie",cookie);
 let body:string|undefined;
 if(action==="login"||action==="register"||action==="sites" && request.method==="POST"){
  if(!request.headers.get("content-type")?.startsWith("application/json"))return Response.json({error:"JSON required"},{status:415,headers});
  const reader=request.body?.getReader();
  const decoder=new TextDecoder();
  let size=0;body="";
  if(reader){while(true){const {done,value}=await reader.read();if(done)break;size+=value.byteLength;if(size>8192){await reader.cancel();return Response.json({error:"Too large"},{status:413,headers});}body+=decoder.decode(value,{stream:true});}body+=decoder.decode();}
  upstream.set("Content-Type","application/json");
 }
 try{
  const r=await fetch((process.env.SITEGUARD_API_URL||"http://127.0.0.1:8000")+"/api/customer/"+action,{method:request.method,headers:upstream,body,cache:"no-store",redirect:"error",signal:AbortSignal.timeout(10000)});
  headers.set("Content-Type","application/json");
  const retry=r.headers.get("Retry-After");if(retry)headers.set("Retry-After",retry);
  for(const c of r.headers.getSetCookie())if(c.startsWith("__Host-siteguard="))headers.append("Set-Cookie",c);
  return new Response(await r.text(),{status:r.status,headers});
 }catch{return Response.json({error:"Customer API unavailable"},{status:503,headers});}
}
export const GET=proxy;
export const POST=proxy;
