alter table if exists public.profiles
add column if not exists ai_memory jsonb not null default '{}'::jsonb;

alter table if exists public.simulation_runs
add column if not exists mode_analysis jsonb not null default '{}'::jsonb;

alter table if exists public.simulation_runs
add column if not exists competitor_analysis jsonb not null default '{}'::jsonb;

alter table if exists public.simulation_runs
add column if not exists ai_room_state jsonb not null default '{"messages": [], "updated_at": null}'::jsonb;

do $$
begin
  perform pg_notify('pgrst', 'reload schema');
exception
  when others then
    null;
end;
$$;
