# Fixder

Fider filled up with example data

## Make the fixture

cp .env.example .env — edit values (JWT_SECRET at minimum).

./scripts/bootstrap.sh — runs docker compose up -d and waits.

Open the Fider UI at http://localhost:3000, create the initial admin user, generate API Key → copy into .env as FIDER_ADMIN_API_KEY.

./scripts/create_ro_user.sh — creates the RO DB user and appends FIDER_RO_CONN to .env.

./scripts/reconnect_postgraphile.sh — restart PostGraphile so it picks up the RO connection.

./scripts/sync_github_issues.py — fetch pydantic/pydantic-ai issues & import them into Fider.

./scripts/dump_fixture.sh — create fixture for safe reloading later.

Whenever you want a fresh start:

./scripts/load_fixture.sh — stops, restores DB+roles, restarts everything (restores RO user too).

If you change .env or RO creds, run ./scripts/reconnect_postgraphile.sh.

## Using

Fider:
admin; admin@local.com

Example query:

>not sure about this

POST http://localhost:5000/graphiql
```
{
  posts(
    filter: {
      tags: { some: { name: { equalTo: "bug" } } }
    }
  ) {
    nodes {
      title
      description
    }
  }
}
```

PostGraphile is configured to export GQL and JSON schemas.
Use the following to access them:
docker compose exec postgraphile cat /tmp/schema.json > schema.json
docker compose exec postgraphile cat /tmp/schema.graphql > schema.graphql 

> This data dump stopped around issue #2355; its still 2k of issues, but IT DOES NOT REPRESENT ALL THE ISSUES AVAILABLE.