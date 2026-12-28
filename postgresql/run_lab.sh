#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
# Only launches a disposable cluster owned by this OS user. No external host.
if [[ $(id -u) == 0 ]]; then
  echo "Run as an unprivileged OS user, not root." >&2; exit 2
fi
if [[ -n ${PG_BIN:-} ]]; then
  PG_BIN=$(realpath "$PG_BIN")
else
  PG_BIN=$(pg_config --bindir)
fi
export LD_LIBRARY_PATH="$(dirname "$PG_BIN")/lib:$(dirname "$PG_BIN")/lib/postgresql${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for b in postgres initdb pg_ctl; do test -x "$PG_BIN/$b"; done
umask 077
work=$(mktemp -d /tmp/hd-rls.XXXXXXXX)
cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -f "$work/data/postmaster.pid" ]]; then
    if ! "$PG_BIN/pg_ctl" -D "$work/data" -m fast -w stop >/dev/null 2>&1; then
      echo "Cluster shutdown failed; retained private directory: $work" >&2
      exit 3
    fi
  fi
  if [[ $rc != 0 && -f "$work/server.log" ]]; then
    tail -40 "$work/server.log" >&2
  fi
  rm -rf -- "$work"
  echo "Disposable cluster removed."
  exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
python -c 'import secrets;print(secrets.token_hex(32))' > "$work/password"
port=$(python -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
# Loopback only; ephemeral SCRAM credentials stored in a mode-0700 directory.
# No Unix socket (not supported in the execution environment).
"$PG_BIN/initdb" -D "$work/data" -U hd_bootstrap --auth-host=scram-sha-256 --auth-local=reject --pwfile="$work/password" --no-locale --encoding=UTF8 >/dev/null
"$PG_BIN/pg_ctl" -D "$work/data" -l "$work/server.log" -o "-h 127.0.0.1 -k '' -p $port" -w start
node lab.mjs "$work/password" "$port"
