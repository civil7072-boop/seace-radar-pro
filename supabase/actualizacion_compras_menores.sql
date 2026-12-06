-- Solo si ya habías ejecutado schema.sql antes de esta versión. Pega y pulsa Run.
alter table procesos add column if not exists fuente text default 'seleccion';
alter table estado add column if not exists mercado timestamptz;
create table if not exists ordenes(id bigserial primary key, ref text unique, ent text, dep text, proveedor text, ruc text, monto numeric,
  fecha text, descr text, tarifa numeric, unidad text, maq text, visto timestamptz default now());
alter table ordenes enable row level security;
revoke all on ordenes from anon, authenticated; grant select on ordenes to authenticated;
drop policy if exists o_sel on ordenes; create policy o_sel on ordenes for select to authenticated using (es_permitido());
update perfil set data = data || '{"rnp":"","fuentes":{"seleccion":true,"menores":true,"requerimientos":true,"mercado":true}}'::jsonb where id = 1;
