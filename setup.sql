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
-- until the owner opens them in the admin panel. A co-owner is added by hand:
-- insert into public.game_owner select id from public.players where nickname = '...';
create table if not exists public.game_owner (
  player uuid primary key references public.players(id) on delete cascade
);
-- there can be more than one owner account (the first version of this table held only one)
do $$ begin
  if exists (select 1 from information_schema.columns where table_schema = 'public' and table_name = 'game_owner' and column_name = 'one') then
    alter table public.game_owner drop column one;
    alter table public.game_owner add primary key (player);
  end if;
end $$;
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
  if not exists (select 1 from public.game_owner) then insert into public.game_owner (player) values (new.id); end if;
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


-- ---------- online play ----------
-- Friends, messages, lobbies and shared wars. Players never touch these tables: every read and write goes through the functions below,
-- which check who is asking. The war itself (war_state) is only read and written by the "war" Edge Function (tools/war/index.ts).
create table if not exists public.social (
  player uuid primary key references public.players(id) on delete cascade,
  code text not null unique,                 -- the friend code
  seen timestamptz not null default now()
);
create table if not exists public.friends (  -- a asked b. ok: b said yes
  a uuid not null references public.players(id) on delete cascade,
  b uuid not null references public.players(id) on delete cascade,
  ok boolean not null default false,
  at timestamptz not null default now(),
  primary key (a, b), check (a <> b)
);
create index if not exists friends_b on public.friends (b);
create table if not exists public.blocks (   -- a blocked b
  a uuid not null references public.players(id) on delete cascade,
  b uuid not null references public.players(id) on delete cascade,
  primary key (a, b)
);
create index if not exists blocks_b on public.blocks (b);
create table if not exists public.messages (
  id bigint generated always as identity primary key,
  a uuid not null references public.players(id) on delete cascade,
  b uuid not null references public.players(id) on delete cascade,
  body text not null check (length(body) between 1 and 500),
  at timestamptz not null default now(),
  read boolean not null default false
);
create index if not exists messages_ab on public.messages (a, b, id);
create index if not exists messages_ba on public.messages (b, a, id);
create table if not exists public.bans (     -- until null: for good
  player uuid primary key references public.players(id) on delete cascade,
  until timestamptz,
  at timestamptz not null default now()
);
create table if not exists public.wars (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  host uuid references public.players(id) on delete set null,
  diff smallint not null default 1 check (diff between 0 and 2),
  status text not null default 'lobby' check (status in ('lobby', 'on', 'over')),
  start_at timestamptz,                      -- when the host's countdown ends
  created_at timestamptz not null default now(),
  ended_at timestamptz
);
alter table public.wars add column if not exists team boolean not null default false; -- all players start as one alliance
create table if not exists public.war_players (
  war uuid not null references public.wars(id) on delete cascade,
  player uuid not null references public.players(id) on delete cascade,
  a2 text check (a2 ~ '^[A-Z]{2}$'),
  doc text not null default 'W' check (doc in ('W', 'E', 'R')),
  joined timestamptz not null default clock_timestamp(),
  seen timestamptz not null default now(),
  gone boolean not null default false,       -- left for good: the computer has the country
  primary key (war, player), unique (war, a2)
);
create index if not exists war_players_player on public.war_players (player) where not gone;
create table if not exists public.war_invites (
  war uuid not null references public.wars(id) on delete cascade,
  player uuid not null references public.players(id) on delete cascade,
  by uuid not null references public.players(id) on delete cascade,
  at timestamptz not null default now(),
  rung boolean not null default false,       -- the phone message went out
  primary key (war, player)
);
create index if not exists war_invites_player on public.war_invites (player);
create table if not exists public.war_state (
  war uuid primary key references public.wars(id) on delete cascade,
  ver bigint not null default 1,
  data text not null,                        -- the war, gzip in base64
  at timestamptz not null default now(),
  busy timestamptz not null default '-infinity'  -- until then one call is working on it
);
do $$ declare t text; begin
  foreach t in array array['social','friends','blocks','messages','bans','wars','war_players','war_invites','war_state'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select, insert, update, delete on public.%I to service_role', t);
  end loop;
end $$;
grant select, insert on public.results to service_role;

-- who is asking: a player with a nickname who is not banned or suspended
create or replace function public.net_me() returns uuid
language plpgsql stable security definer set search_path = '' as $$
declare u uuid := (select auth.uid()); t timestamptz; begin
  if u is null or not exists (select 1 from public.players where id = u) then raise exception 'Sign in first' using errcode = 'P0001'; end if;
  select coalesce(until, 'infinity') into t from public.bans where player = u and (until is null or until > now());
  if t = 'infinity' then raise exception 'You are banned from online play' using errcode = 'P0001';
  elsif t is not null then raise exception 'You are suspended from online play until %', to_char(t at time zone 'utc', 'YYYY-MM-DD"T"HH24:MI:SS"Z"') using errcode = 'P0001'; end if;
  return u;
end $$;
-- easy to read out loud: no 0, O, 1, I or L
create or replace function public.net_code(n int) returns text language sql volatile set search_path = '' as $$
  select string_agg(substr('ABCDEFGHJKMNPQRSTUVWXYZ23456789', 1 + (get_byte(extensions.gen_random_bytes(1), 0) % 31), 1), '') from generate_series(1, n)
$$;
create or replace function public.net_friends(x uuid, y uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.friends where ok and ((a = x and b = y) or (a = y and b = x)))
$$;
-- a player can be in up to 3 lobbies and running wars at once. This is the newest one
create or replace function public.net_war(u uuid) returns uuid
language sql stable security definer set search_path = '' as $$
  select w.id from public.war_players p join public.wars w on w.id = p.war
  where p.player = u and not p.gone and w.status <> 'over' order by w.created_at desc limit 1
$$;
create or replace function public.net_count(u uuid) returns bigint
language sql stable security definer set search_path = '' as $$
  select count(*) from public.war_players p join public.wars w on w.id = p.war where p.player = u and not p.gone and w.status <> 'over'
$$;
-- the game a call is about: g when the player is in it, or the newest one when the page did not say which
create or replace function public.net_in(u uuid, g uuid) returns uuid
language sql stable security definer set search_path = '' as $$
  select case when g is null then public.net_war(u) else (select w.id from public.war_players p join public.wars w on w.id = p.war
    where w.id = g and p.player = u and not p.gone and w.status <> 'over') end
$$;

-- everything the friends screen and the badge need, in one go
create or replace function public.net_home() returns json
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); r json; begin
  insert into public.social (player, code) values (u, public.net_code(8)) on conflict (player) do update set seen = now();
  select json_build_object(
    'code', (select code from public.social where player = u),
    'friends', (select coalesce(json_agg(x order by x.unread desc, x.online desc, lower(x.nick)), '[]') from (
      select p.id, p.nickname as nick, coalesce(s.seen > now() - interval '90 seconds', false) as online,
        (select count(*) from public.messages m where m.a = p.id and m.b = u and not m.read) as unread,
        public.net_war(p.id) is not null as playing
      from public.friends f join public.players p on p.id = case when f.a = u then f.b else f.a end
      left join public.social s on s.player = p.id
      where f.ok and (f.a = u or f.b = u)) x),
    'asks', (select coalesce(json_agg(json_build_object('id', p.id, 'nick', p.nickname) order by f.at), '[]')
      from public.friends f join public.players p on p.id = f.a where f.b = u and not f.ok),
    'sent', (select coalesce(json_agg(json_build_object('id', p.id, 'nick', p.nickname) order by f.at), '[]')
      from public.friends f join public.players p on p.id = f.b where f.a = u and not f.ok),
    'blocked', (select coalesce(json_agg(json_build_object('id', p.id, 'nick', p.nickname) order by lower(p.nickname)), '[]')
      from public.blocks k join public.players p on p.id = k.b where k.a = u),
    'invites', (select coalesce(json_agg(json_build_object('war', w.id, 'code', w.code, 'by', p.nickname,
        'players', (select count(*) from public.war_players q where q.war = w.id and not q.gone)) order by i.at desc), '[]')
      from public.war_invites i join public.wars w on w.id = i.war join public.players p on p.id = i.by
      where i.player = u and w.status = 'lobby'),
    'war', (select json_build_object('id', w.id, 'status', w.status, 'a2', q.a2) from public.wars w join public.war_players q on q.war = w.id and q.player = u
      where not q.gone and (w.status <> 'over' or w.ended_at > now() - interval '7 days') order by w.status = 'over', w.created_at desc limit 1),
    'wars', (select coalesce(json_agg(json_build_object('id', x.id, 'status', x.status, 'code', x.code, 'a2', x.a2, 'left', extract(epoch from x.start_at - now()), 'host', x.host = u,
        'names', (select coalesce(json_agg(p.nickname order by z.joined), '[]') from public.war_players z join public.players p on p.id = z.player where z.war = x.id and z.player <> u and not z.gone))
        order by x.status = 'over', x.created_at), '[]') from (
      select w.*, q.a2 from public.wars w join public.war_players q on q.war = w.id and q.player = u
      where not q.gone and (w.status <> 'over' or w.ended_at > now() - interval '7 days') order by w.status = 'over', w.created_at desc limit 6) x)
  ) into r;
  return r;
end $$;

create or replace function public.friend_add(friend_code text) returns text
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); f uuid; n text; begin
  select s.player, p.nickname into f, n from public.social s join public.players p on p.id = s.player
    where s.code = upper(regexp_replace(friend_code, '[^A-Za-z0-9]', '', 'g'));
  if f is null then raise exception 'No player has that friend code' using errcode = 'P0001'; end if;
  if f = u then raise exception 'That is your own code' using errcode = 'P0001'; end if;
  if public.net_friends(u, f) then raise exception 'You are already friends with %', n using errcode = 'P0001'; end if;
  if exists (select 1 from public.blocks where a = u and b = f) then raise exception 'You blocked %. Unblock them first', n using errcode = 'P0001'; end if;
  if exists (select 1 from public.blocks where a = f and b = u) then return n; end if; -- looks sent, so a block stays private
  if (select count(*) from public.friends where a = u or b = u) >= 200 then raise exception 'Your friends list is full' using errcode = 'P0001'; end if;
  update public.friends set ok = true where a = f and b = u;  -- they had asked already
  if not found then insert into public.friends (a, b) values (u, f) on conflict do nothing; end if;
  return n;
end $$;
create or replace function public.friend_answer(friend uuid, yes boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  if yes then update public.friends set ok = true where a = friend and b = u;
  else delete from public.friends where a = friend and b = u and not ok; end if;
end $$;
-- also takes back a request
create or replace function public.friend_remove(friend uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  delete from public.friends where (a = u and b = friend) or (a = friend and b = u);
end $$;
create or replace function public.friend_block(friend uuid, block boolean) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  if not block then delete from public.blocks where a = u and b = friend; return; end if;
  if friend = u or (select count(*) from public.blocks where a = u) >= 500 then return; end if;
  insert into public.blocks (a, b) select u, id from public.players where id = friend on conflict do nothing;
  delete from public.friends where (a = u and b = friend) or (a = friend and b = u);
  delete from public.war_invites where (player = u and by = friend) or (player = friend and by = u);
end $$;

-- the newest messages with a friend; opening them marks theirs as read
create or replace function public.chat_read(friend uuid, after bigint default 0) returns json
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); r json; begin
  if not public.net_friends(u, friend) then raise exception 'You can only message friends' using errcode = 'P0001'; end if;
  update public.messages set read = true where a = friend and b = u and not read;
  select coalesce(json_agg(json_build_object('id', x.id, 'me', x.a = u, 'text', x.body, 'at', x.at) order by x.id), '[]') into r from (
    select * from public.messages m where m.id > after and ((m.a = u and m.b = friend) or (m.a = friend and m.b = u)) order by m.id desc limit 60) x;
  return r;
end $$;
create or replace function public.chat_send(friend uuid, message text) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); t text := btrim(message); begin
  if not public.net_friends(u, friend) then raise exception 'You can only message friends' using errcode = 'P0001'; end if;
  if length(coalesce(t, '')) = 0 then return; end if;
  if (select count(*) from public.messages where a = u and at > now() - interval '1 minute') >= 20 then raise exception 'Slow down a little' using errcode = 'P0001'; end if;
  insert into public.messages (a, b, body) values (u, friend, left(t, 500));
  -- only the last 200 with each friend are kept
  delete from public.messages where id in (select id from public.messages where (a = u and b = friend) or (a = friend and b = u) order by id desc offset 200);
end $$;

-- ---------- lobbies: up to 10 players, one country each ----------
-- game: which of the player's games, see net_in
drop function if exists public.lobby_get(), public.lobby_make(), public.lobby_join(text), public.lobby_pick(text, text), public.lobby_timer(numeric), public.lobby_level(int), public.lobby_kick(uuid), public.lobby_invite(uuid);
create or replace function public.lobby_get(game uuid default null) returns json
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); w uuid := public.net_in(u, game); r json; begin
  if w is null then return null; end if;
  update public.war_players set seen = now() where war = w and player = u;
  update public.social set seen = now() where player = u;
  select json_build_object('id', g.id, 'code', g.code, 'diff', g.diff, 'team', g.team, 'status', g.status, 'host', g.host = u,
    'left', extract(epoch from g.start_at - now()),
    'players', (select json_agg(json_build_object('id', p.id, 'nick', p.nickname, 'a2', q.a2, 'doc', q.doc, 'host', p.id = g.host, 'me', p.id = u,
        'here', q.seen > now() - interval '20 seconds') order by q.joined)
      from public.war_players q join public.players p on p.id = q.player where q.war = g.id and not q.gone),
    'invited', (select coalesce(json_agg(i.player), '[]') from public.war_invites i where i.war = g.id))
  into r from public.wars g where g.id = w;
  return r;
end $$;
create or replace function public.lobby_make() returns uuid
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); w uuid; begin
  perform pg_advisory_xact_lock(hashtext('war' || u::text));
  if public.net_count(u) >= 3 then raise exception 'You are in 3 online games already. Leave one first' using errcode = 'P0001'; end if;
  if (select count(*) from public.wars where host = u and created_at > now() - interval '1 hour') >= 20 then raise exception 'Too many new games. Try again later' using errcode = 'P0001'; end if;
  insert into public.wars (code, host) values (public.net_code(6), u) returning id into w;
  insert into public.war_players (war, player) values (w, u); return w;
end $$;
create or replace function public.lobby_join(game_code text) returns uuid
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); g public.wars; begin
  perform pg_advisory_xact_lock(hashtext('war' || u::text));
  select * into g from public.wars where code = upper(regexp_replace(game_code, '[^A-Za-z0-9]', '', 'g')) for update;
  if g.id is null or g.status = 'over' then raise exception 'No game has that code' using errcode = 'P0001'; end if;
  if public.net_in(u, g.id) is not null then return g.id; end if;
  if public.net_count(u) >= 3 then raise exception 'You are in 3 online games already. Leave one first' using errcode = 'P0001'; end if;
  if g.status <> 'lobby' then raise exception 'That war has already started' using errcode = 'P0001'; end if;
  if exists (select 1 from public.blocks where a = g.host and b = u) then raise exception 'No game has that code' using errcode = 'P0001'; end if;
  if (select count(*) from public.war_players where war = g.id) >= 10 then raise exception 'That game is full (10 players)' using errcode = 'P0001'; end if;
  insert into public.war_players (war, player) values (g.id, u);
  delete from public.war_invites where war = g.id and player = u; return g.id;
end $$;
create or replace function public.lobby_pick(nation text, doctrine text, game uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  update public.war_players p set a2 = nation, doc = doctrine from public.wars w
    where w.id = p.war and w.status = 'lobby' and p.player = u and not p.gone and w.id = public.net_in(u, game);
exception when unique_violation then raise exception 'Another player just took that country' using errcode = 'P0001';
end $$;
-- the host's buttons. minutes: 0 starts now, null stops the countdown
create or replace function public.lobby_timer(minutes numeric, game uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  if minutes < 0 or minutes > 1440 then raise exception 'Pick up to 24 hours' using errcode = 'P0001'; end if;
  update public.wars set start_at = now() + minutes * interval '1 minute' where host = u and status = 'lobby' and id = public.net_in(u, game);
end $$;
create or replace function public.lobby_level(level int, game uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  update public.wars set diff = level where host = u and status = 'lobby' and id = public.net_in(u, game);
end $$;
create or replace function public.lobby_team(together boolean, game uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  update public.wars set team = coalesce(together, false) where host = u and status = 'lobby' and id = public.net_in(u, game);
end $$;
create or replace function public.lobby_kick(who uuid, game uuid default null) returns void
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); begin
  delete from public.war_players p using public.wars w where w.id = p.war and w.host = u and w.status = 'lobby' and p.player = who and who <> u and w.id = public.net_in(u, game);
end $$;
create or replace function public.lobby_invite(friend uuid, game uuid default null) returns uuid
language plpgsql security definer set search_path = '' as $$
declare u uuid := public.net_me(); w uuid := public.net_in(u, game); begin
  if not public.net_friends(u, friend) then raise exception 'You can only invite friends' using errcode = 'P0001'; end if;
  if not exists (select 1 from public.wars where id = w and status = 'lobby') then raise exception 'Create a game first' using errcode = 'P0001'; end if;
  if exists (select 1 from public.war_players where war = w and player = friend) then return w; end if;
  insert into public.war_invites (war, player, by) values (w, friend, u) on conflict (war, player) do update set by = u, at = now();
  return w;
end $$;
create or replace function public.lobby_decline(game uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin delete from public.war_invites where war = game and player = public.net_me(); end $$;
-- takes a player out of a lobby (the next player becomes the host) or out of a war (the computer gets the country)
create or replace function public.net_out(u uuid, g uuid) returns void
language plpgsql security definer set search_path = '' as $$
declare s text; begin
  select status into s from public.wars where id = g for update;
  if s = 'lobby' then
    delete from public.war_players where war = g and player = u;
    if not exists (select 1 from public.war_players where war = g) then delete from public.wars where id = g;
    else update public.wars set start_at = null, host = (select player from public.war_players where war = g order by joined limit 1) where id = g and host = u; end if;
  else update public.war_players set gone = true where war = g and player = u; end if;
end $$;
create or replace function public.lobby_leave(game uuid) returns void
language plpgsql security definer set search_path = '' as $$
begin perform public.net_out(public.net_me(), game); end $$;

-- ---------- owner: find, ban and suspend players ----------
create or replace function public.admin_find(q text) returns json
language plpgsql stable security definer set search_path = '' as $$
begin
  if not public.is_owner() then raise exception 'Owner only' using errcode = '42501'; end if;
  return (select coalesce(json_agg(x), '[]') from (
    select p.id, p.nickname as nick, p.created_at as joined, o.player is not null as owner, b.player is not null as banned, b.until,
      (select w.status from public.wars w where w.id = public.net_war(p.id)) as war
    from public.players p left join public.game_owner o on o.player = p.id
    left join public.bans b on b.player = p.id and (b.until is null or b.until > now())
    where position(lower(btrim(q)) in lower(p.nickname)) > 0 and (length(btrim(q)) > 0 or b.player is not null)
       or (length(btrim(q)) = 0 and b.player is not null)
    order by lower(p.nickname) = lower(btrim(q)) desc, lower(p.nickname) limit 25) x);
end $$;
-- hours: 0 lifts it, null is for good
create or replace function public.admin_ban(who uuid, hours int) returns void
language plpgsql security definer set search_path = '' as $$
declare g uuid; begin
  if not public.is_owner() then raise exception 'Owner only' using errcode = '42501'; end if;
  if exists (select 1 from public.game_owner where player = who) then raise exception 'That is an owner' using errcode = 'P0001'; end if;
  if hours = 0 then delete from public.bans where player = who; return; end if;
  insert into public.bans (player, until) values (who, now() + hours * interval '1 hour') on conflict (player) do update set until = excluded.until, at = now();
  for g in select w.id from public.wars w join public.war_players p on p.war = w.id where p.player = who and w.status = 'lobby' loop perform public.net_out(who, g); end loop;
end $$;

-- ---------- for the "war" Edge Function only ----------
-- take: this call wants to change the war. Only one can at a time, the others get no data and try again a moment later
create or replace function public.war_load(p uuid, g uuid, have bigint default 0, take boolean default false) returns json
language plpgsql security definer set search_path = '' as $$
declare r json; mine boolean := true; begin
  if take and exists (select 1 from public.war_state where war = g) then
    update public.war_state set busy = clock_timestamp() + interval '6 seconds' where war = g and busy < clock_timestamp(); mine := found;
    if not mine then return json_build_object('wait_turn', true); end if;
  end if;
  if p is not null then update public.war_players set seen = now() where war = g and player = p and not gone; update public.social set seen = now() where player = p; end if;
  select json_build_object('status', w.status, 'diff', w.diff, 'team', w.team, 'wait', extract(epoch from w.start_at - now()), 'ver', s.ver, 'data', case when s.ver is distinct from have then s.data end,
    'players', (select json_agg(json_build_object('id', q.player, 'n', y.nickname, 'a2', q.a2, 'doc', q.doc, 'gone', q.gone, 'seen', extract(epoch from q.seen) * 1000,
        'own', exists (select 1 from public.game_owner o where o.player = q.player),
        'ban', exists (select 1 from public.bans b where b.player = q.player and (b.until is null or b.until > now()))) order by q.joined)
      from public.war_players q join public.players y on y.id = q.player where q.war = w.id))
  into r from public.wars w left join public.war_state s on s.war = w.id where w.id = g;
  return r;
end $$;
-- saves only on top of the version it was read from, so two calls at once can never undo each other
create or replace function public.war_save(g uuid, was bigint, state text, done boolean) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if was = 0 then
    update public.wars set status = 'on' where id = g and status = 'lobby' and start_at <= now() + interval '2 seconds'; if not found then return false; end if;
    insert into public.war_state (war, data) values (g, state); delete from public.war_invites where war = g; return true;
  end if;
  update public.war_state set data = state, ver = ver + 1, at = now(), busy = '-infinity' where war = g and ver = was; if not found then return false; end if;
  if done then update public.wars set status = 'over', ended_at = now() where id = g and status = 'on'; end if;
  return true;
end $$;
create or replace function public.war_free(g uuid) returns void language sql security definer set search_path = '' as $$
  update public.war_state set busy = '-infinity' where war = g
$$;
-- an invite is announced on the friend's phone once
create or replace function public.war_ring(p uuid, g uuid, friend uuid) returns text
language plpgsql security definer set search_path = '' as $$
declare n text; begin
  update public.war_invites set rung = true where war = g and player = friend and by = p and not rung; if not found then return null; end if;
  select nickname into n from public.players where id = p; return n;
end $$;

-- every 5 minutes: start lobbies whose countdown ran out, play on wars nobody is looking at, and clean up
create or replace function public.war_tick() returns void language plpgsql security definer set search_path = '' as $$
begin
  delete from public.wars where status = 'lobby' and created_at < now() - interval '2 days'
    and not exists (select 1 from public.war_players p where p.war = wars.id and p.seen > now() - interval '12 hours');
  delete from public.wars where status = 'over' and ended_at < now() - interval '30 days';
  update public.wars set status = 'over', ended_at = now() where status = 'on'
    and not exists (select 1 from public.war_players p where p.war = wars.id and not p.gone and p.seen > now() - interval '7 days');
  perform net.http_post(
    url := 'https://svnezsixhtqtvdqlvvec.supabase.co/functions/v1/war',
    headers := jsonb_build_object('content-type', 'application/json', 'x-cron', (select secret from public.alert_private)),
    body := jsonb_build_object('op', 'tick', 'war', w.id), timeout_milliseconds := 20000)
  from public.wars w left join public.war_state s on s.war = w.id
  where (w.status = 'on' and s.at < now() - interval '4 minutes') or (w.status = 'lobby' and w.start_at < now() - interval '20 seconds') limit 40;
end $$;

do $$ declare f record; begin
  for f in select p.oid::regprocedure as sig, p.proname as n from pg_proc p where p.pronamespace = 'public'::regnamespace
      and (p.proname ~ '^(net|friend|chat|lobby)_' or p.proname in ('admin_find', 'admin_ban', 'war_load', 'war_save', 'war_free', 'war_ring', 'war_tick')) loop
    execute format('revoke all on function %s from public, anon, authenticated, service_role', f.sig);
    if f.n ~ '^(friend|chat|lobby)_' or f.n in ('net_home', 'admin_find', 'admin_ban') then execute format('grant execute on function %s to authenticated', f.sig); end if;
    if f.n in ('war_load', 'war_save', 'war_free', 'war_ring') then execute format('grant execute on function %s to service_role', f.sig); end if;
  end loop;
end $$;
select cron.schedule('war-tick', '*/5 * * * *', 'select public.war_tick()');
