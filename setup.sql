-- Iron Meridian: database setup.
-- Run this in a NEW Supabase project made just for this game, not in Crypto Rush's project.
-- Supabase > SQL Editor > New query > paste everything > Run. It is safe to run twice.

create table if not exists public.players (
  id uuid primary key references auth.users(id) on delete cascade,
  nickname text not null check (nickname ~ '^[A-Za-z0-9_]{3,16}$'),
  created_at timestamptz not null default now()
);
create unique index if not exists players_nickname_key on public.players (lower(nickname));

create table if not exists public.saves (
  player uuid primary key references public.players(id) on delete cascade,
  gid text not null check (length(gid) <= 60),
  nation text not null check (length(nation) <= 60),
  hours integer not null check (hours >= 0),
  over boolean not null default false,
  data jsonb not null check (pg_column_size(data) < 3000000),
  updated_at timestamptz not null default now()
);

create table if not exists public.results (
  id bigint generated always as identity primary key,
  player uuid not null references public.players(id) on delete cascade,
  gid text not null check (length(gid) <= 60),
  nation text not null check (length(nation) <= 60),
  difficulty smallint not null check (difficulty between 0 and 2),
  days integer not null check (days > 0),
  provinces integer not null check (provinces >= 0),
  won boolean not null,
  created_at timestamptz not null default now(),
  unique (player, gid)
);

-- Players can only touch their own rows. Signed-in players can see nicknames and results.
alter table public.players enable row level security;
alter table public.saves   enable row level security;
alter table public.results enable row level security;

drop policy if exists "read players" on public.players;
create policy "read players" on public.players for select to authenticated using (true);
drop policy if exists "add self" on public.players;
create policy "add self" on public.players for insert to authenticated with check (id = (select auth.uid()));

drop policy if exists "own save" on public.saves;
create policy "own save" on public.saves for all to authenticated
  using (player = (select auth.uid())) with check (player = (select auth.uid()));

drop policy if exists "read results" on public.results;
create policy "read results" on public.results for select to authenticated using (true);
drop policy if exists "add own result" on public.results;
create policy "add own result" on public.results for insert to authenticated with check (player = (select auth.uid()));

create or replace view public.leaderboard with (security_invoker = true) as
  select p.nickname,
         count(*) filter (where r.won) as wins,
         count(*) as wars,
         min(r.days) filter (where r.won) as best_days
  from public.players p join public.results r on r.player = p.id
  group by p.id, p.nickname;

revoke all on public.players, public.saves, public.results, public.leaderboard from anon, authenticated;
grant select, insert on public.players, public.results to authenticated;
grant select, insert, update, delete on public.saves to authenticated;
grant select on public.leaderboard to authenticated;
