-- Run in SQL Editor of your own Supabase project.
create table if not exists public.logi_admins (user_id uuid primary key references auth.users(id) on delete cascade);
create table if not exists public.logi_vehicles (
 id bigint generated always as identity primary key, owner_id uuid not null references auth.users(id),
 plate text not null, driver text not null, vehicle_type text not null, capacity_kg double precision not null check(capacity_kg>0),
 status text not null default 'Свободен' check(status in ('Свободен','Занят','На обслуживании')), unique(owner_id,plate), unique(owner_id,id));
create table if not exists public.logi_orders (
 id bigint generated always as identity primary key, owner_id uuid not null references auth.users(id),
 client text not null, cargo text not null, city_from text not null, city_to text not null,
 weight_kg double precision not null check(weight_kg>0), cost_kzt double precision not null check(cost_kzt>=0), due_date date not null,
 status text not null default 'Новый' check(status in ('Новый','В пути','Доставлен','Задерживается')),
 created_at timestamp not null default (now() at time zone 'UTC'), vehicle_id bigint,
 foreign key(owner_id,vehicle_id) references public.logi_vehicles(owner_id,id));
alter table public.logi_admins enable row level security;
alter table public.logi_orders enable row level security;
alter table public.logi_vehicles enable row level security;
revoke all on public.logi_admins,public.logi_orders,public.logi_vehicles from anon,authenticated;
grant select on public.logi_orders,public.logi_vehicles to authenticated;
create or replace function public.logi_is_admin() returns boolean language sql stable security definer set search_path='' as $$ select exists(select 1 from public.logi_admins where user_id=auth.uid()) $$;
revoke all on function public.logi_is_admin() from public,anon;
grant execute on function public.logi_is_admin() to authenticated;
drop policy if exists logi_read on public.logi_orders;
create policy logi_read on public.logi_orders for select to authenticated using (owner_id=auth.uid() or public.logi_is_admin());
drop policy if exists logi_read on public.logi_vehicles;
create policy logi_read on public.logi_vehicles for select to authenticated using (owner_id=auth.uid() or public.logi_is_admin());
create or replace function public.logi_mutate(action text,payload jsonb) returns jsonb language plpgsql security definer set search_path='' as $$
declare u uuid:=auth.uid(); oid bigint; o public.logi_orders%rowtype; v public.logi_vehicles%rowtype; op text;
begin
 if u is null then raise exception 'Требуется вход'; end if;
 perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(u::text,0));
 oid:=(payload->>'id')::bigint;
 if action='add_order' then
 insert into public.logi_orders(owner_id,client,cargo,city_from,city_to,weight_kg,cost_kzt,due_date) values(u,payload->>'client',payload->>'cargo',payload->>'city_from',payload->>'city_to',(payload->>'weight_kg')::double precision,(payload->>'cost_kzt')::double precision,(payload->>'due_date')::date);
 elsif action='add_vehicle' then
 insert into public.logi_vehicles(owner_id,plate,driver,vehicle_type,capacity_kg) values(u,upper(trim(payload->>'plate')),trim(payload->>'driver'),payload->>'vehicle_type',(payload->>'capacity')::double precision);
 elsif action='manage_vehicle' then
 select * into v from public.logi_vehicles where id=oid and owner_id=u;
 if not found then raise exception 'Автомобиль недоступен'; end if;
 if exists(select 1 from public.logi_orders where owner_id=u and vehicle_id=oid) then raise exception 'Автомобиль назначен на заказ'; end if;
 op:=payload->>'operation';
 if op='Удалить' then delete from public.logi_vehicles where id=oid and owner_id=u;
 elsif op in ('Свободен','На обслуживании') then update public.logi_vehicles set status=op where id=oid and owner_id=u;
 else raise exception 'Недопустимое действие'; end if;
 elsif action in ('status','delete_order','assign') then
 select * into o from public.logi_orders where id=oid and owner_id=u;
 if not found then raise exception 'Заказ недоступен'; end if;
 if action='assign' then
 if o.vehicle_id is not null or o.status='Доставлен' then raise exception 'Заказ недоступен для назначения'; end if;
 select * into v from public.logi_vehicles where owner_id=u and status='Свободен' and capacity_kg>=o.weight_kg order by capacity_kg,id limit 1;
 if not found then raise exception 'Нет подходящего свободного транспорта'; end if;
 update public.logi_orders set vehicle_id=v.id where id=oid and owner_id=u;
 update public.logi_vehicles set status='Занят' where id=v.id and owner_id=u;
 return to_jsonb(v.plate);
 end if;
 if action='delete_order' or payload->>'status'='Доставлен' then
 update public.logi_vehicles set status='Свободен' where id=o.vehicle_id and owner_id=u;
 update public.logi_orders set vehicle_id=null where id=oid and owner_id=u;
 end if;
 if action='delete_order' then delete from public.logi_orders where id=oid and owner_id=u;
 else update public.logi_orders set status=payload->>'status' where id=oid and owner_id=u; end if;
 else raise exception 'Недопустимое действие'; end if;
 return 'null'::jsonb;
end $$;
revoke all on function public.logi_mutate(text,jsonb) from public,anon;
grant execute on function public.logi_mutate(text,jsonb) to authenticated;
-- After registering and confirming your own account, run separately with your real email:
-- insert into public.logi_admins(user_id) select id from auth.users where email='YOUR_EMAIL' on conflict do nothing;
