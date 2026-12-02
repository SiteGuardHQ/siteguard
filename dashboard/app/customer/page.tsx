"use client";
import {useState, useEffect, type FormEvent} from "react";

export default function Customer(){
 const [mode,setMode]=useState("login");
 const [email,setEmail]=useState("");
 const [password,setPassword]=useState("");
 const [show,setShow]=useState(false);
 const [message,setMessage]=useState("");
 const [busy,setBusy]=useState(false);
 const [signedIn,setSignedIn]=useState(false);
 const [count,setCount]=useState(0);
 async function load(){
  const r=await fetch("/api/customer/history",{cache:"no-store"});
  if(r.ok){const data=await r.json();setCount(data.snapshots.length);setSignedIn(true);}
  else if(r.status===401)setSignedIn(false);
 }
 useEffect(()=>{void load().catch(()=>{});},[]);
 async function submit(e:FormEvent<HTMLFormElement>){
  e.preventDefault();setBusy(true);setMessage("");
  try{
   const r=await fetch("/api/customer/"+mode,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email,password})});
   if(!r.ok)throw new Error(r.status===404?"Customer access is not enabled.":r.status===403?"This action is disabled.":"Unable to complete request. Check your details.");
   setPassword("");
   if(mode==="register"){setMode("login");setMessage("Account created. Please sign in.");}
   else await load();
  }catch(e){setMessage(e instanceof Error?e.message:"Request failed.");}finally{setBusy(false);}
 }
 async function logout(){
  try{const r=await fetch("/api/customer/logout",{method:"POST"});if(!r.ok)throw new Error();setSignedIn(false);setCount(0);setMessage("Signed out.");}catch{setMessage("Logout failed. Please retry.");}
 }
 return <main style={{maxWidth:480}}><span className="brand">◈ SITEGUARD</span><h1>{signedIn?"Your workspace":mode==="login"?"Welcome back":"Create an account"}</h1><section className="panel">{signedIn?<><p>Stored monitoring snapshots: {count}</p><button className="refresh" onClick={()=>void logout()}>Sign out</button></>:<form onSubmit={submit} style={{display:"grid",gap:12}}><label htmlFor="email">Email</label><input id="email" type="email" autoComplete="email" required maxLength={254} value={email} onChange={e=>setEmail(e.target.value)}/><label htmlFor="password">Password</label><input id="password" type={show?"text":"password"} autoComplete={mode==="login"?"current-password":"new-password"} minLength={12} maxLength={256} required value={password} onChange={e=>setPassword(e.target.value)}/><label><input type="checkbox" checked={show} onChange={e=>setShow(e.target.checked)}/> Show password</label><button className="refresh" disabled={busy}>{busy?"Please wait…":mode==="login"?"Sign in":"Register"}</button><button type="button" className="refresh" onClick={()=>{setMode(mode==="login"?"register":"login");setPassword("");setMessage("");}}>{mode==="login"?"Create an account":"Back to sign in"}</button></form>}{message&&<p role="status">{message}</p>}</section><footer>Experimental customer access · HTTPS required</footer></main>;
}
