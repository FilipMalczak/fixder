# Fixder

Fider filled up with example data.

I needed a realistic system that I could build an agent/chatbot for. I decided for Fider
as it is OSS and has a readable DB schema and fed it with issues from GH.

It allows you to run prepopulated Fider, its backing Postgres DB with prepared RO user, and PostGraphile running via that user over Fiders DB (which auto-exposes DB state as GraphQL).

## Use it

Copy ./.env.example to ./.env; it should be enough as defaults for loading prepared fixture.

Start with:
./scripts/bootstrap.sh
It runs docker compose up -d and waits. You don't need to do it every time, but its good to
set up empty system before you load the fixture.

Then run
./scripts/load_fixture.sh
Which will stop Postgres, and replace its state with state from ./fixture

### GQL schema

PostGraphile is configured to export GQL and JSON schemas.
Use the following to access them:
docker compose exec postgraphile cat /tmp/schema.json > schema.json
docker compose exec postgraphile cat /tmp/schema.graphql > schema.graphql 

## Make the fixture

cp .env.example .env — edit values (at least GITHUB_TOKEN; you might wanna replace JWT_SECRET and you will need to replace FIDER_ADMIN_API_KEY in later step).

./scripts/bootstrap.sh — runs docker compose up -d and waits.

Open the Fider UI at http://localhost:3000, create the initial admin user, generate API Key → copy into .env as FIDER_ADMIN_API_KEY. Use any email you want, it will land in MailHog (http://localhost:8025) anyway.

./scripts/create_ro_user.sh — creates the RO DB user and appends FIDER_RO_CONN to .env.

./scripts/reconnect_postgraphile.sh — restart PostGraphile so it picks up the RO connection.

./scripts/sync_github_issues.py — fetch pydantic/pydantic-ai issues from GH & import them into Fider. This is likely to take quite a while.

./scripts/dump_fixture.sh — create fixture for safe reloading later.

Whenever you want a fresh start:

./scripts/load_fixture.sh — stops, restores DB+roles, restarts everything (restores RO user too).

If you change .env or RO creds, run ./scripts/reconnect_postgraphile.sh.
