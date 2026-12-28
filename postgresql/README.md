# HarborDesk local PostgreSQL RLS lab

This is a disposable synthetic database exercise, not a deployment script. It never uses your existing database or application data. Run as a non-root OS user in an isolated development environment. The runner creates a temporary cluster, chooses an available local port, binds exclusively to loopback, uses random SCRAM passwords and shuts down and removes the cluster on exit. Do not copy its bootstrap role handling into production.

## Prerequisites

- PostgreSQL 16 server tools (postgres, initdb, pg_ctl), from a trusted maintained distribution.
- Node.js (tested on 24.24.0), npm, Python 3 available as python, Bash.
- Install the locked driver dependencies in this lab directory using:

```sh
npm ci --ignore-scripts
```

Use the server tools from your installed PostgreSQL. If your pg_config does not point to the selected installation, set PG_BIN to its bin directory.

```sh
PG_BIN="$(pg_config --bindir)" bash run_lab.sh
PG_BIN="$(pg_config --bindir)" python mutation_check.py
```

The scripts expect local loopback binding and connections to be allowed. There is no external database URL or credential argument. Do not point the lab SQL at an existing database. A failure stops the run rather than recording a pass. If clean shutdown fails, the runner leaves the private temporary directory for investigation.

## Evidence

Observed in the author's isolated Linux environment: PostgreSQL 16.16, node-postgres 8.16.3, Node 24.24.0. All 36 assertions passed and all five targeted policy mutations were detected. The independent native server was sourced from a pinned third-party embedded distribution for this temporary test; the package registry integrity was checked, not a separate source-code or publisher audit. Prefer an approved PostgreSQL distribution for your own reproducibility and production work. The distribution and node_modules are not included in this ZIP.

The exercise covers the two RLS models, actual distinct login authentication, selected writes and role privileges, same-backend pool reuse, separate concurrent backends, rollback and stale custom setting behavior, grant withdrawal, and final synthetic data integrity. The PostgreSQL server and client authenticate locally via ephemeral credentials, not real tenant authentication. No PgBouncer, cloud-managed DB, application membership or production access path is tested.
