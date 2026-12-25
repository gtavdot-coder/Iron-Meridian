# Online wars

`index.ts` and `push.ts` are the Supabase Edge Function `war` (deployed with the JWT check off, it checks the caller itself).
It runs shared wars with the rules of the published page: `warHost` and everything above the
`// ---------- rendering ----------` line of `index.html`. So publish the page first and deploy the function after it.
A running copy picks up a new page within 15 minutes.

Tables, lobby, friends, messages and bans are in `setup.sql` under "online play". A pg_cron job (`war-tick`, every 5 minutes)
plays on wars nobody is looking at and starts lobbies whose countdown ran out.
