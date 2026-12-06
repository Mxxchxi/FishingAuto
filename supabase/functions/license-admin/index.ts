Deno.serve(async(req)=>{
 const reply=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json","Cache-Control":"no-store"}});
 if(req.method!=="POST")return reply({ok:false,code:"METHOD"},405);
 try{
 const raw=await req.text();if(raw.length>4096)return reply({ok:false,code:"BAD_REQUEST"},400);
 const b=JSON.parse(raw);if(typeof b.password!=="string"||b.password.length<1||new TextEncoder().encode(b.password).length>72)return reply({ok:false,code:"DENIED"},401);
 const url=Deno.env.get("SUPABASE_URL"),secret=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");if(!url||!secret)throw Error("configuration");
 const db=async(path:string,body?:unknown,method="POST")=>{const r=await fetch(url+"/rest/v1/"+path,{method,headers:{apikey:secret,Authorization:"Bearer "+secret,"Content-Type":"application/json",Prefer:"return=representation"},...(body===undefined?{}:{body:JSON.stringify(body)})});if(!r.ok)throw Error("database");const t=await r.text();return t?JSON.parse(t):null};
 const hash=async(s:string)=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,"0")).join("");
 const ip=(req.headers.get("x-forwarded-for")||"unknown").split(",").at(-1)!.trim();
 if(!await db("rpc/fa_rate_check",{p_bucket:await hash("admin-ip:"+ip)}))return reply({ok:false,code:"RATE_LIMIT"},429);
 if(!await db("rpc/fa_verify_admin",{p_password:b.password}))return reply({ok:false,code:"DENIED"},401);
 const fields="id,key_hash,note,revoked,duration_days,expires_at,hwid_hash,activated_at,last_seen";
 if(b.action==="login")return reply({ok:true});
 if(b.action==="list")return reply({ok:true,server_time:new Date().toISOString(),rows:await db("fa_licenses?select="+fields+"&order=created_at.desc&limit=1000",undefined,"GET")});
 if(b.action==="create"){
 if(!(b.days===null||(Number.isInteger(b.days)&&b.days>=1&&b.days<=36500))||typeof b.note!=="string"||b.note.length>200)return reply({ok:false,code:"BAD_REQUEST"},400);
 const key="FA-"+Array.from(crypto.getRandomValues(new Uint8Array(24)),x=>x.toString(16).padStart(2,"0")).join("").toUpperCase();
 await db("fa_licenses",{key_hash:await hash(key),duration_days:b.days,note:b.note});return reply({ok:true,key});
 }
 if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(b.id||""))return reply({ok:false,code:"BAD_REQUEST"},400);
 if(b.action==="rename"){
  if(typeof b.name!=="string"||typeof b.expected_name!=="string"||b.name.trim().length===0||Array.from(b.name.trim()).length>200||Array.from(b.expected_name).length>200)return reply({ok:false,code:"BAD_NAME"},400);
  return reply(await db("rpc/fa_rename_license",{p_id:b.id,p_name:b.name.trim(),p_expected:b.expected_name}));
 }
 if(b.action==="history")return reply({ok:true,rows:await db("fa_license_adjustments?license_id=eq."+b.id+"&order=id.desc&limit=200",undefined,"GET")});
 if(b.action==="adjust_preview"||b.action==="adjust_apply"){
  if(!["delta","lifetime","timed"].includes(b.mode)||!(b.days==null||Number.isInteger(b.days)&&Math.abs(b.days)<=36500)||b.expiry!=null||(b.action==="adjust_apply"&&!/^[a-f0-9]{32}$/.test(b.token||"")))return reply({ok:false,code:"BAD_REQUEST"},400);
  return reply(await db("rpc/fa_adjust_license",{p_id:b.id,p_mode:b.mode,p_days:b.days??null,p_expiry:null,p_expected:b.token??null,p_apply:b.action==="adjust_apply"}));
 }
 if(b.action==="delete"){
 const rows=await db("fa_licenses?id=eq."+b.id+"&select=id",undefined,"DELETE");
 return reply({ok:rows.length===1,code:rows.length===1?"DELETED":"NOT_FOUND"},rows.length===1?200:404);
 }
 const changes=b.action==="reset"?{hwid_hash:null}:b.action==="revoke"?{revoked:true}:b.action==="enable"?{revoked:false}:null;
 if(!changes)return reply({ok:false,code:"BAD_REQUEST"},400);
 const rows=await db("fa_licenses?id=eq."+b.id,changes,"PATCH");return reply({ok:rows.length===1,code:rows.length===1?"OK":"NOT_FOUND"});
 }catch{return reply({ok:false,code:"SERVER_ERROR"},500)}
});