-- Applied migration fa_name_management_v1121
alter table public.fa_license_adjustments add column before_name text, add column after_name text;
CREATE OR REPLACE FUNCTION public.fa_adjust_license(p_id uuid, p_mode text, p_days integer, p_expiry timestamp with time zone, p_expected text, p_apply boolean)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
declare l public.fa_licenses%rowtype; d integer; e timestamptz; t timestamptz:=clock_timestamp(); token text;
begin
 select * into l from public.fa_licenses where id=p_id for update;
 if not found then return jsonb_build_object('ok',false,'code','NOT_FOUND');end if;
 token:=md5(jsonb_build_array(l.duration_days,l.expires_at,l.activated_at,l.revoked)::text);
 if p_apply is null or (p_apply and p_expected is distinct from token) then return jsonb_build_object('ok',false,'code','STALE_PREVIEW');end if;
 d:=l.duration_days;e:=l.expires_at;
 if p_mode='delta' then
  if d is null or p_days is null or p_days=0 or p_days not between -36500 and 36500 then return jsonb_build_object('ok',false,'code','BAD_DAYS');end if;
  if l.activated_at is null then
   d:=d+p_days;
   if d not between 1 and 36500 then return jsonb_build_object('ok',false,'code','UNUSED_MIN_1_DAY');end if;
  else
   e:=case when p_days>0 then greatest(e,t)+p_days*interval '24 hours' else greatest(t,e+p_days*interval '24 hours') end;
  end if;
 elsif p_mode='lifetime' then d:=null;e:=null;
 elsif p_mode='timed' then
  if p_days is null or p_days not between 1 and 36500 then return jsonb_build_object('ok',false,'code','BAD_DAYS');end if;
  d:=p_days;e:=case when l.activated_at is null then null else t+p_days*interval '24 hours' end;
 else return jsonb_build_object('ok',false,'code','BAD_MODE');
 end if;
 if p_apply then
  update public.fa_licenses set duration_days=d,expires_at=e where id=l.id;
  insert into public.fa_license_adjustments(license_id,operation,before_duration,after_duration,before_expiry,after_expiry) values(l.id,p_mode,l.duration_days,d,l.expires_at,e);
 end if;
 return jsonb_build_object('ok',true,'token',token,'server_time',t,'before_days',l.duration_days,'after_days',d,'before_expiry',l.expires_at,'after_expiry',e,'activated_at',l.activated_at,'revoked',l.revoked);
end $function$
;
CREATE OR REPLACE FUNCTION public.fa_rename_license(p_id uuid, p_name text, p_expected text)
 RETURNS jsonb
 LANGUAGE plpgsql
 SET search_path TO ''
AS $function$
declare l public.fa_licenses%rowtype; n text;
begin
 n:=btrim(p_name);
 if n is null or char_length(n) not between 1 and 200 or n ~ '[[:cntrl:]]' then return jsonb_build_object('ok',false,'code','BAD_NAME');end if;
 select * into l from public.fa_licenses where id=p_id for update;
 if not found then return jsonb_build_object('ok',false,'code','NOT_FOUND');end if;
 if l.note is distinct from p_expected then return jsonb_build_object('ok',false,'code','STALE_NAME');end if;
 if l.note=n then return jsonb_build_object('ok',true,'code','UNCHANGED','name',n);end if;
 update public.fa_licenses set note=n where id=l.id;
 insert into public.fa_license_adjustments(license_id,operation,before_duration,after_duration,before_expiry,after_expiry,before_name,after_name) values(l.id,'rename',l.duration_days,l.duration_days,l.expires_at,l.expires_at,l.note,n);
 return jsonb_build_object('ok',true,'code','RENAMED','name',n);
end $function$
;
revoke all on function public.fa_adjust_license(uuid,text,integer,timestamptz,text,boolean) from public,anon,authenticated;
grant execute on function public.fa_adjust_license(uuid,text,integer,timestamptz,text,boolean) to service_role;
revoke all on function public.fa_rename_license(uuid,text,text) from public,anon,authenticated;
grant execute on function public.fa_rename_license(uuid,text,text) to service_role;
