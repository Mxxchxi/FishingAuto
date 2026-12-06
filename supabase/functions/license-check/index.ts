Deno.serve(async(req)=>{
 const reply=(data:unknown,status=200)=>new Response(JSON.stringify(data),{status,headers:{"Content-Type":"application/json","Cache-Control":"no-store"}});
 if(req.method!=="POST")return reply({ok:false,code:"METHOD"},405);
 try{
 const raw=await req.text();if(raw.length>2048)return reply({ok:false,code:"BAD_REQUEST"},400);
 const b=JSON.parse(raw);if(typeof b.key!=="string"||!/^FA-[A-F0-9]{48}$/.test(b.key)||typeof b.hwid!=="string"||!/^[a-f0-9]{64}$/.test(b.hwid))return reply({ok:false,code:"BAD_REQUEST"},400);
 const hash=async(s:string)=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(s))),x=>x.toString(16).padStart(2,"0")).join("");
 const url=Deno.env.get("SUPABASE_URL"),secret=Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
 if(!url||!secret)throw Error("Missing server configuration");
 const rpc=async(name:string,body:unknown)=>{const r=await fetch(url+"/rest/v1/rpc/"+name,{method:"POST",headers:{apikey:secret,Authorization:"Bearer "+secret,"Content-Type":"application/json"},body:JSON.stringify(body)});if(!r.ok)throw Error("Database error");return await r.json()};
 const ip=(req.headers.get("x-forwarded-for")||"unknown").split(",").at(-1)!.trim();
 if(!await rpc("fa_rate_check",{p_bucket:await hash("ip:"+ip)}))return reply({ok:false,code:"RATE_LIMIT"},429);
 const kh=await hash(b.key);
 if(!await rpc("fa_rate_check",{p_bucket:await hash("key:"+kh)}))return reply({ok:false,code:"RATE_LIMIT"},429);
 const result=await rpc("fa_check_license",{p_key_hash:kh,p_hwid_hash:b.hwid});return reply({...result,server_time:new Date().toISOString()});
 }catch{return reply({ok:false,code:"SERVER_OR_REQUEST_ERROR"},500)}
});