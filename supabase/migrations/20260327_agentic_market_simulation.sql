create extension if not exists "pgcrypto";

create or replace function public.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = timezone('utc', now());
  return new;
end;
$$;

create table if not exists public.profiles (
  id uuid primary key references auth.users (id) on delete cascade,
  email text not null,
  full_name text,
  avatar_url text,
  plan_tier text not null default 'starter' check (plan_tier in ('starter', 'pro', 'enterprise')),
  stripe_customer_id text unique,
  subscription_status text not null default 'inactive',
  created_at timestamptz not null default timezone('utc', now()),
  updated_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.simulation_runs (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.profiles (id) on delete cascade,
  product_name text not null,
  config jsonb not null,
  summary jsonb not null,
  model_metrics jsonb not null,
  market_summary jsonb not null,
  agent_highlights jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default timezone('utc', now())
);

create table if not exists public.simulation_day_metrics (
  id bigint generated always as identity primary key,
  run_id uuid not null references public.simulation_runs (id) on delete cascade,
  day_index integer not null check (day_index > 0),
  buyers integer not null check (buyers >= 0),
  waiting integer not null check (waiting >= 0),
  leaving integer not null check (leaving >= 0),
  revenue numeric(12, 2) not null check (revenue >= 0),
  conversion_rate numeric(6, 4) not null check (conversion_rate >= 0),
  average_satisfaction numeric(6, 4) not null check (average_satisfaction >= 0),
  social_proof numeric(6, 4) not null check (social_proof >= 0),
  missed_hits integer not null default 0 check (missed_hits >= 0),
  created_at timestamptz not null default timezone('utc', now()),
  unique (run_id, day_index)
);

create index if not exists profiles_plan_tier_idx on public.profiles (plan_tier);
create index if not exists simulation_runs_user_created_idx on public.simulation_runs (user_id, created_at desc);
create index if not exists simulation_day_metrics_run_day_idx on public.simulation_day_metrics (run_id, day_index);

drop trigger if exists set_profiles_updated_at on public.profiles;
create trigger set_profiles_updated_at
before update on public.profiles
for each row
execute procedure public.set_updated_at();

alter table public.profiles enable row level security;
alter table public.simulation_runs enable row level security;
alter table public.simulation_day_metrics enable row level security;

drop policy if exists "profiles_select_self" on public.profiles;
create policy "profiles_select_self"
on public.profiles
for select
using ((select auth.uid()) = id);

drop policy if exists "profiles_insert_self" on public.profiles;
create policy "profiles_insert_self"
on public.profiles
for insert
with check ((select auth.uid()) = id);

drop policy if exists "profiles_update_self" on public.profiles;
create policy "profiles_update_self"
on public.profiles
for update
using ((select auth.uid()) = id)
with check ((select auth.uid()) = id);

drop policy if exists "simulation_runs_select_owner" on public.simulation_runs;
create policy "simulation_runs_select_owner"
on public.simulation_runs
for select
using ((select auth.uid()) = user_id);

drop policy if exists "simulation_runs_insert_owner" on public.simulation_runs;
create policy "simulation_runs_insert_owner"
on public.simulation_runs
for insert
with check ((select auth.uid()) = user_id);

drop policy if exists "simulation_runs_update_owner" on public.simulation_runs;
create policy "simulation_runs_update_owner"
on public.simulation_runs
for update
using ((select auth.uid()) = user_id)
with check ((select auth.uid()) = user_id);

drop policy if exists "simulation_day_metrics_select_owner" on public.simulation_day_metrics;
create policy "simulation_day_metrics_select_owner"
on public.simulation_day_metrics
for select
using (
  exists (
    select 1
    from public.simulation_runs
    where simulation_runs.id = simulation_day_metrics.run_id
      and simulation_runs.user_id = (select auth.uid())
  )
);

drop policy if exists "simulation_day_metrics_insert_owner" on public.simulation_day_metrics;
create policy "simulation_day_metrics_insert_owner"
on public.simulation_day_metrics
for insert
with check (
  exists (
    select 1
    from public.simulation_runs
    where simulation_runs.id = simulation_day_metrics.run_id
      and simulation_runs.user_id = (select auth.uid())
  )
);
