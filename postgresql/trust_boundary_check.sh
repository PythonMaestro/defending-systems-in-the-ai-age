#!/usr/bin/env bash
# IR-01 defensive verification: demonstrate what session-context RLS does and
# does NOT protect, on a disposable synthetic cluster. Teaching evidence only.
#
# Proves, against a live PostgreSQL server:
#   TB-01  an unset tenant setting matches nothing (fail-closed, not open)
#   TB-02  a shared-role session can RE-SET its own tenant  -> session context
#          is NOT authenticated tenant authority
#   TB-03  a role-bound tenant CANNOT be escaped with SET   -> authority derives
#          from authentication, not from a mutable setting
#   TB-04  FORCE ROW LEVEL SECURITY constrains the table owner too
#   TB-05  a BYPASSRLS role defeats every policy             -> RLS is not a
#          defence against over-privileged roles
#
# No external host or credential argument. Loopback only. Synthetic data.
set -euo pipefail
cd "$(dirname "$0")"
if [[ $(id -u) == 0 ]]; then echo "Run as an unprivileged OS user, not root." >&2; exit 2; fi

if [[ -n ${PG_BIN:-} ]]; then PG_BIN=$(realpath "$PG_BIN"); else PG_BIN=$(pg_config --bindir); fi
export LD_LIBRARY_PATH="$(dirname "$PG_BIN")/lib:$(dirname "$PG_BIN")/lib/postgresql${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
for b in postgres initdb pg_ctl psql; do test -x "$PG_BIN/$b"; done
umask 077
work=$(mktemp -d /tmp/hd-tb.XXXXXXXX)
cleanup() {
  local rc=$?
  trap - EXIT
  if [[ -f "$work/data/postmaster.pid" ]]; then
    "$PG_BIN/pg_ctl" -D "$work/data" -m fast -w stop >/dev/null 2>&1 || {
      echo "Cluster shutdown failed; retained private directory: $work" >&2; exit 3; }
  fi
  rm -rf -- "$work"
  echo "Disposable cluster removed."
  exit "$rc"
}
trap cleanup EXIT; trap 'exit 130' INT; trap 'exit 143' TERM

python3 -c 'import secrets;print(secrets.token_hex(32))' > "$work/password"
port=$(python3 -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1]);s.close()')
"$PG_BIN/initdb" -D "$work/data" -U hd_bootstrap --auth-host=scram-sha-256 \
  --auth-local=reject --pwfile="$work/password" --no-locale --encoding=UTF8 >/dev/null
"$PG_BIN/pg_ctl" -D "$work/data" -l "$work/server.log" -o "-h 127.0.0.1 -k '' -p $port" -w start >/dev/null
export PGPASSWORD; PGPASSWORD=$(cat "$work/password")
pg() { "$PG_BIN/psql" -X -q -h 127.0.0.1 -p "$port" -U "$1" -d postgres -v ON_ERROR_STOP=1 -At -c "$2"; }
as_boot() { pg hd_bootstrap "$1"; }

PASS=0; FAIL=0
check() { # check <id> <description> <expected> <actual>
  if [[ "$3" == "$4" ]]; then printf 'PASS %-6s %s\n' "$1" "$2"; PASS=$((PASS+1))
  else printf 'FAIL %-6s %s (expected=%q actual=%q)\n' "$1" "$2" "$3" "$4"; FAIL=$((FAIL+1)); fi
}

as_boot "$(cat setup.sql)" >/dev/null
pw=$(cat "$work/password")
for r in hd_reader hd_writer hd_north hd_south; do as_boot "ALTER ROLE $r PASSWORD '$pw';" >/dev/null; done
# setup.sql already seeds north/shared-1 and south/shared-1. Add one more north
# row so the two tenants have different row counts and cannot be confused.
# setup.sql already seeds north/shared-1 and south/shared-1. Add one more north
# row so the two tenants have different row counts and cannot be confused.
# Seeded as the bootstrap superuser: under FORCE ROW LEVEL SECURITY even the
# table owner is policy-constrained, which TB-04 below demonstrates directly.
as_boot "INSERT INTO hd.ticket VALUES ('north','n-2','North synthetic ticket 2');" >/dev/null
total=$(as_boot "SELECT count(*) FROM hd.ticket;")
check TB-00 "synthetic rows loaded (3 total, 2 north / 1 south)" "3" "$total"

# TB-01 unset tenant setting must match nothing, not everything.
n=$(pg hd_reader "SELECT count(*) FROM hd.ticket;")
check TB-01 "unset tenant setting returns 0 rows (fail-closed)" "0" "$n"
n=$(pg hd_reader "SET harbordesk.tenant_id = ''; SELECT count(*) FROM hd.ticket;")
check TB-01b "empty tenant setting returns 0 rows (fail-closed)" "0" "$n"

# TB-02 a shared-role session can reassign its own tenant at will.
n=$(pg hd_reader "SET harbordesk.tenant_id = 'north'; SELECT count(*) FROM hd.ticket;")
check TB-02a "shared role sees 2 rows as tenant 'north'" "2" "$n"
n=$(pg hd_reader "SET harbordesk.tenant_id = 'north'; SET harbordesk.tenant_id = 'south'; SELECT count(*) FROM hd.ticket;")
check TB-02b "SAME session re-SET to 'south' and saw south data (session context is NOT authority)" "1" "$n"

# TB-03 a role-bound tenant cannot be escaped by SET.
n=$(pg hd_north "SELECT count(*) FROM hd.ticket;")
check TB-03a "role-bound hd_north sees its own 2 rows with no setting at all" "2" "$n"
# The role-bound policy is USING (tenant_id = 'north'); it does not consult the
# session setting at all, so SET has no effect whatsoever. The visible tenant set
# is the assertion that matters: south must never appear.
n=$(pg hd_north "SET harbordesk.tenant_id = 'south'; SELECT string_agg(DISTINCT tenant_id, ',' ORDER BY tenant_id) FROM hd.ticket;")
check TB-03b "hd_north still sees ONLY north after SET to 'south' (setting is ignored)" "north" "$n"
n=$(pg hd_north "SET harbordesk.tenant_id = 'south'; SELECT count(*) FROM hd.ticket WHERE tenant_id = 'south';")
check TB-03c "hd_north reaches 0 south rows regardless of the session setting" "0" "$n"

# TB-04 FORCE RLS constrains the table owner too.
as_boot "ALTER ROLE hd_owner LOGIN PASSWORD '$pw';" >/dev/null
n=$(pg hd_owner "SELECT count(*) FROM hd.ticket;")
check TB-04 "table owner is constrained by FORCE ROW LEVEL SECURITY" "0" "$n"

# TB-05 a BYPASSRLS role defeats every policy.
as_boot "CREATE ROLE hd_bypass LOGIN BYPASSRLS PASSWORD '$pw'; GRANT USAGE ON SCHEMA hd TO hd_bypass; GRANT SELECT ON hd.ticket TO hd_bypass;" >/dev/null
n=$(pg hd_bypass "SELECT count(*) FROM hd.ticket;")
check TB-05 "BYPASSRLS role reads ALL tenants - RLS does not contain over-privilege" "3" "$n"

echo
echo "RESULT: trust boundary check - ${PASS} passed, ${FAIL} failed"
[[ $FAIL -eq 0 ]]
