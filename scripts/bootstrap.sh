#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."

# load .env
if [ -f .env ]; then
  set -o allexport; source .env; set +o allexport;
else
  echo ".env not found — copy .env.example -> .env and edit as needed."; exit 1
fi

echo "Starting containers..."
docker compose up -d

echo "Gving Postgres 5sec to get ready..."
sleep 5

echo "Waiting for Fider to be up (port ${FIDER_PORT:-3000})..."
./scripts/wait-for.sh localhost ${FIDER_PORT:-3000} 90 || echo "Fider might still be warming up — check the container logs."

cat <<EOF

NEXT MANUAL STEP (one time only):
  1) Open your browser at ${FIDER_HOST:-http://localhost:3000}
  2) Complete the Fider first-run setup (create admin user). Once logged-in as Admin:
     Settings -> API Key -> Regenerate API Key
  3) Copy that API key into your .env as FIDER_ADMIN_API_KEY

Why one manual step? Fider requires an initial admin/user creation via web UI on first run; creating an admin via DB directly is fragile across versions. After you set FIDER_ADMIN_API_KEY in .env, you can proceed to automated data import and the remaining scripts.

After you set FIDER_ADMIN_API_KEY, run:
  ./scripts/create_ro_user.sh
  ./scripts/sync_github_issues.py   # will import pydantic-ai issues
  ./scripts/dump_fixture.sh        # create a fixture with DB dump and role SQL

EOF