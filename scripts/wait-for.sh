#!/usr/bin/env bash
# Wait for a TCP host:port to be available (used by bootstrap)
# usage: wait-for.sh host port timeout_seconds
set -euo pipefail
host="$1"; port="$2"; timeout=${3:-60}
for i in $(seq 1 $timeout); do
  if nc -z "$host" "$port" 2>/dev/null; then
    echo "OK $host:$port"
    exit 0
  fi
  sleep 1
done
echo "Timeout waiting for $host:$port" >&2
exit 1