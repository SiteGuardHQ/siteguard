export const dynamic="force-dynamic";
export async function DELETE(request:Request,{params}:{params:Promise<{siteId:string}>}){
 const {siteId}=await params;
 const headers={"Cache-Control":"no-store","Content-Type":"application/json"};
 const origin=request.headers.get("origin");
 if(!origin||origin!==process.env.SITEGUARD_CUSTOMER_ORIGIN)return Response.json({error:"Invalid origin"},{status:403,headers});
 if(!/^[a-f0-9]{32}$/.test(siteId))return Response.json({error:"Invalid ID"},{status:404,headers});
 const cookie=request.headers.get("cookie")?.split(";").map(s=>s.trim()).find(s=>/^__Host-siteguard=[A-Za-z0-9_-]{43}$/.test(s));
 if(!cookie)return Response.json({error:"Unauthorized"},{status:401,headers});
 try{
 const r=await fetch((process.env.SITEGUARD_API_URL||"http://127.0.0.1:8000")+"/api/customer/sites/"+siteId,{method:"DELETE",headers:{Origin:origin,Cookie:cookie},cache:"no-store",redirect:"error",signal:AbortSignal.timeout(10000)});
 return new Response(await r.text(),{status:r.status,headers});
 }catch{return Response.json({error:"Customer API unavailable"},{status:503,headers});}
}
