-- Nations Decoded: database setup.
-- Run this in a NEW Supabase project made just for this game, not in Crypto Rush's project.
-- Supabase > SQL Editor > New query > paste everything > Run. It is safe to run twice.

create table if not exists public.players (
  id uuid primary key references auth.users(id) on delete cascade,
  nickname text not null check (nickname ~ '^[A-Za-z0-9_]{2,16}$'),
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

-- ---------- owner and admin panel ----------
-- The FIRST account made becomes the owner. After that, new accounts are closed
-- until the owner opens them in the admin panel.
create table if not exists public.game_owner (
  one boolean primary key default true check (one),
  player uuid not null references public.players(id) on delete cascade
);
create table if not exists public.game_settings (
  one boolean primary key default true check (one),
  signups boolean not null default false
);
insert into public.game_settings default values on conflict do nothing;
alter table public.game_owner enable row level security;
alter table public.game_settings enable row level security;
revoke all on public.game_owner, public.game_settings from anon, authenticated;

create or replace function public.gate_new_player() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if exists (select 1 from public.game_owner)
     and not (select signups from public.game_settings) then
    raise exception 'New accounts are closed';
  end if;
  return new;
end $$;
create or replace function public.first_player_owns() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.game_owner (player) values (new.id) on conflict do nothing;
  return new;
end $$;
drop trigger if exists gate_new_player on public.players;
create trigger gate_new_player before insert on public.players
  for each row execute function public.gate_new_player();
drop trigger if exists first_player_owns on public.players;
create trigger first_player_owns after insert on public.players
  for each row execute function public.first_player_owns();

create or replace function public.is_owner() returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.game_owner where player = (select auth.uid()))
$$;
create or replace function public.admin_info() returns json
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_owner() then raise exception 'Owner only' using errcode = '42501'; end if;
  return json_build_object(
    'signups', (select signups from public.game_settings),
    'players', (select coalesce(json_agg(x order by x.joined), '[]'::json) from (
      select p.nickname, p.created_at as joined, (o.player is not null) as owner,
             s.nation, s.hours, s.over, s.updated_at as saved,
             (select count(*) from public.results r where r.player = p.id) as wars,
             (select count(*) from public.results r where r.player = p.id and r.won) as wins
      from public.players p
      left join public.saves s on s.player = p.id
      left join public.game_owner o on o.player = p.id
      order by p.created_at limit 200) x));
end $$;
create or replace function public.admin_set_signups(open boolean) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if not public.is_owner() then raise exception 'Owner only' using errcode = '42501'; end if;
  update public.game_settings set signups = open where one;
end $$;
revoke all on function public.gate_new_player(), public.first_player_owns(), public.is_owner(),
  public.admin_info(), public.admin_set_signups(boolean) from public, anon, authenticated;
grant execute on function public.is_owner(), public.admin_info(), public.admin_set_signups(boolean) to authenticated;

-- ---------- phone alerts ----------
-- Every 10 minutes the database asks the "alerts" Edge Function (tools/alerts/index.ts) to play on the wars of
-- players who are away and have alerts on. It never changes a save: the played-on war is kept in "away".
create extension if not exists pg_net with schema extensions;
create extension if not exists pg_cron;

create table if not exists public.alert_subs (
  endpoint text primary key check (length(endpoint) <= 1000 and endpoint ~ '^https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|web\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)/'),
  player uuid not null default auth.uid() references public.players(id) on delete cascade,
  p256dh text not null check (length(p256dh) <= 120),
  auth text not null check (length(auth) <= 60),
  created_at timestamptz not null default now()
);
create index if not exists alert_subs_player on public.alert_subs (player);
create table if not exists public.away (
  player uuid primary key references public.players(id) on delete cascade,
  gid text not null,
  base timestamptz not null,  -- the save this was played on from
  hours integer not null,
  data text not null,         -- the war, gzip in base64
  done boolean not null default false,
  at timestamptz not null default now()
);
create table if not exists public.alert_private (
  one boolean primary key default true check (one),
  secret text not null default encode(extensions.gen_random_bytes(24), 'hex'),
  vapid jsonb
);
insert into public.alert_private default values on conflict do nothing;

alter table public.alert_subs enable row level security;
alter table public.away enable row level security;
alter table public.alert_private enable row level security;
drop policy if exists "own alerts" on public.alert_subs;
create policy "own alerts" on public.alert_subs for all to authenticated
  using (player = (select auth.uid())) with check (player = (select auth.uid()));
drop policy if exists "own away" on public.away;
create policy "own away" on public.away for select to authenticated using (player = (select auth.uid()));
revoke all on public.alert_subs, public.away, public.alert_private from anon, authenticated;
grant select, insert, update, delete on public.alert_subs to authenticated;
grant select on public.away to authenticated;
grant select, insert, update, delete on public.alert_subs, public.away, public.alert_private to service_role;
grant select on public.saves, public.game_owner to service_role;

create or replace function public.alert_tick() returns void language sql security definer set search_path = '' as $$
  select net.http_post(
    url := 'https://svnezsixhtqtvdqlvvec.supabase.co/functions/v1/alerts',
    headers := jsonb_build_object('content-type', 'application/json', 'x-cron', (select secret from public.alert_private)),
    body := jsonb_build_object('player', s.player), timeout_milliseconds := 20000)
  from public.saves s
  where not s.over and s.updated_at < now() - interval '4 minutes' and s.updated_at > now() - interval '8 days'
    and exists (select 1 from public.alert_subs a where a.player = s.player)
    and not exists (select 1 from public.away w where w.player = s.player and w.base = s.updated_at and w.done)
  limit 40;
$$;
revoke all on function public.alert_tick() from public, anon, authenticated;
select cron.schedule('war-alerts', '*/10 * * * *', 'select public.alert_tick()');
