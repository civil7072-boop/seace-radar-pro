-- SEACE Maquinaria Radar Pro. Pega todo en Supabase > SQL Editor y pulsa Run.
create table if not exists procesos(
  id bigint generated always as identity unique,
  nom text primary key, ent text, dep text, prov text, tipo text, etapa text default 'convocado',
  obj text, monto numeric default 0, fin text, sc int default 0, est text, maq text, res text,
  rk jsonb default '[]', ia jsonb, cron jsonb default '[]', docs jsonb default '[]',
  ganador text, ganador_ruc text, monto_adj numeric, fecha_adj text, fuente text default 'seleccion',
  crm int, rev int default 0, avisado boolean default false, visto timestamptz default now());
create table if not exists perfil(id int primary key check (id = 1), data jsonb not null);
create table if not exists logs(id bigserial primary key, ts timestamptz default now(), msg text);
create table if not exists estado(id int primary key check (id = 1), ultima timestamptz, corriendo boolean default false, mercado timestamptz);
create table if not exists permitidos(email text primary key);
create table if not exists ordenes(id bigserial primary key, ref text unique, ent text, dep text, proveedor text, ruc text, monto numeric,
  fecha text, descr text, tarifa numeric, unidad text, maq text, visto timestamptz default now());

insert into perfil(id, data) values (1, '{"empresa":"Mi empresa","deptos":["Cusco","Apurímac"],
 "equipos":{"volquete":25,"retroexcavadora":25,"excavadora":15,"cargador frontal":15,"movimiento de tierras":15,"material excedente":15},
 "terminos":["alquiler de volquete","alquiler de retroexcavadora","alquiler de maquinaria pesada","movimiento de tierras","material excedente","descolmatación","mantenimiento camino vecinal","defensa ribereña","trocha carrozable","mejoramiento carretera"],
 "umbral":75,"bases":"telegram","razon":"","ruc":"","tel":"","correo":"","rnp":"","fuentes":{"seleccion":true,"menores":true,"requerimientos":true,"mercado":true}}') on conflict do nothing;
insert into estado(id) values (1) on conflict do nothing;

-- CAMBIA estos correos por el tuyo y el de tu amigo. Solo ellos podrán ver los datos.
insert into permitidos(email) values ('civil7072@gmail.com'), ('amigo@correo.com') on conflict do nothing;

create or replace function es_permitido() returns boolean language sql stable security definer set search_path = public as
$$ select exists(select 1 from permitidos where lower(email) = lower(auth.jwt() ->> 'email')) $$;

alter table procesos enable row level security; alter table perfil enable row level security;
alter table ordenes enable row level security; alter table logs enable row level security; alter table estado enable row level security; alter table permitidos enable row level security;
revoke all on procesos, perfil, logs, estado, permitidos, ordenes from anon, authenticated;
grant select on procesos, logs, estado, ordenes to authenticated;
grant update (rev, crm) on procesos to authenticated;
grant select, update (data) on perfil to authenticated;
drop policy if exists p_sel on procesos; create policy p_sel on procesos for select to authenticated using (es_permitido());
drop policy if exists p_upd on procesos; create policy p_upd on procesos for update to authenticated using (es_permitido()) with check (es_permitido());
drop policy if exists f_sel on perfil; create policy f_sel on perfil for select to authenticated using (es_permitido());
drop policy if exists f_upd on perfil; create policy f_upd on perfil for update to authenticated using (es_permitido()) with check (es_permitido());
drop policy if exists l_sel on logs; create policy l_sel on logs for select to authenticated using (es_permitido());
drop policy if exists e_sel on estado; create policy e_sel on estado for select to authenticated using (es_permitido());
drop policy if exists o_sel on ordenes; create policy o_sel on ordenes for select to authenticated using (es_permitido());
