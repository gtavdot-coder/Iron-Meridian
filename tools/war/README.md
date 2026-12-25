# Online wars

`index.ts` and `push.ts` are the Supabase Edge Function `war` (deployed with the JWT check off, it checks the caller itself).
It runs shared wars with the rules of the published page: `warHost` and everything above the
`// ---------- rendering ----------` line of `index.html`. So publish the page first and deploy the function after it.
A running copy asks for a new page once a minute.

Tables, lobby, friends, messages and bans are in `setup.sql` under "online play". A pg_cron job (`war-tick`, every 5 minutes)
plays on wars nobody is looking at and starts lobbies whose countdown ran out.
A call only plays for a moment. When the war is still behind the clock after it, the function calls itself again (up to 20 times), and so does `alerts` for solo wars.
