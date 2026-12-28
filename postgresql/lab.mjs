// Real PostgreSQL connection tests; synthetic data; no external targets.
import pg from "pg";
import assert from "node:assert/strict";
import { readFileSync, statSync } from "node:fs";
import { randomBytes } from "node:crypto";
const {Client, Pool} = pg;
const passwordFile = process.argv[2];
const port = Number(process.argv[3]);
assert.match(passwordFile ?? "", /^\/tmp\/hd-rls\.[A-Za-z0-9]+\/password$/);
assert.equal(statSync(passwordFile).mode & 0o777, 0o600);
assert(Number.isInteger(port) && port > 1024 && port < 65536);
const credentials = {hd_bootstrap:readFileSync(passwordFile,"utf8").trim()};
for (const role of ["hd_reader","hd_writer","hd_north","hd_south"])
  credentials[role]=randomBytes(32).toString("hex");
const config = user => ({
  host:"127.0.0.1", port, database:"postgres", user,
  password:credentials[user],
  connectionTimeoutMillis:5000, statement_timeout:5000
});
const clients = [];
const connect = async user => {
  const c = new Client(config(user));
  await c.connect(); clients.push(c);
  assert.equal((await c.query("SELECT current_user AS u")).rows[0].u,user);
  return c;
};
let passed = 0;
const test = async (id, name, f) => {
  await f();
  passed++;
  console.log(`PASS ${id}: ${name}`);
};
const visible = async client => (await client.query(
  "SELECT tenant_id, ticket_id FROM hd.ticket ORDER BY 1, 2"
)).rows.map(r=>r.tenant_id+":"+r.ticket_id);
const bind = (client,tenant,local=true) => client.query(
  "SELECT set_config('harbordesk.tenant_id',$1,$2)", [tenant,local]
);
const expect = async (fn,code) => assert.rejects(fn,e=>e.code===code);
const inTx = async (c, fn) => {
  await c.query("BEGIN");
  try { await fn(); await c.query("COMMIT"); }
  catch (e) { await c.query("ROLLBACK"); throw e; }
};
const assertVisible = async (c, rows) => assert.deepEqual(await visible(c),rows);
let pool;
try {
  const bootstrap=await connect("hd_bootstrap");
  const server=(await bootstrap.query("SELECT version() AS v")).rows[0].v;
  console.log("Server:",server);
  console.log("Node:",process.version,"pg:",(await import("node:module")).createRequire(import.meta.url)("pg/package.json").version);
  await bootstrap.query(readFileSync(new URL("./setup.sql",import.meta.url),"utf8"));
  // Fixed role names and locally generated hex strings only.
  for (const role of ["hd_reader","hd_writer","hd_north","hd_south"])
    await bootstrap.query(`ALTER ROLE ${role} PASSWORD '${credentials[role]}'`);
  const reader=await connect("hd_reader");
  const writer=await connect("hd_writer");
  const north=await connect("hd_north");
  const south=await connect("hd_south");
  const N=["north:shared-1"], S=["south:shared-1"];
  await test("RLS-01","runtime attributes and no role memberships",async()=>{
    const rows=(await bootstrap.query(
      "SELECT rolname, rolsuper, rolbypassrls, rolcreaterole, rolcreatedb, rolinherit FROM pg_roles WHERE rolname IN ('hd_reader','hd_writer','hd_north','hd_south')"
    )).rows;
    assert.equal(rows.length,4);
    for(const r of rows) for(const k of ["rolsuper","rolbypassrls","rolcreaterole","rolcreatedb","rolinherit"]) assert.equal(r[k],false);
    assert.equal((await bootstrap.query("SELECT count(*)::int AS n FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname IN ('hd_reader','hd_writer','hd_north','hd_south')")).rows[0].n,0);
  });
  await test("RLS-02","RLS enabled and forced, separate owner",async()=>{
    const r=(await bootstrap.query("SELECT relrowsecurity, relforcerowsecurity, pg_get_userbyid(relowner) AS owner FROM pg_class WHERE oid='hd.ticket'::regclass")).rows[0];
    assert.deepEqual(r,{relrowsecurity:true,relforcerowsecurity:true,owner:"hd_owner"});
  });
  await test("RLS-03","missing context denies all rows",()=>assertVisible(reader,[]));
  await test("RLS-04","empty context denies all rows",()=>inTx(reader,async()=>{await bind(reader,""); await assertVisible(reader,[]);}));
  await test("RLS-05","North read only North, no query predicate",()=>inTx(reader,async()=>{await bind(reader,"north");await assertVisible(reader,N);}));
  await test("RLS-06","South read only South",()=>inTx(reader,async()=>{await bind(reader,"south");await assertVisible(reader,S);}));
  await test("RLS-07","unknown context denies all rows",()=>inTx(reader,async()=>{await bind(reader,"unknown");await assertVisible(reader,[]);}));
  await test("RLS-08","shared context is not authentication: explicit trusted-role rebind changes visible rows",()=>inTx(reader,async()=>{await bind(reader,"north");await assertVisible(reader,N);await bind(reader,"south");await assertVisible(reader,S);}));
  await test("RLS-09","reader cannot insert even under valid scope",async()=>{await expect(()=>inTx(reader,async()=>{await bind(reader,"north");await reader.query("INSERT INTO hd.ticket VALUES ('north','read-only','x')");}),"42501");});
  await test("RLS-10","reader cannot update or delete",async()=>{
    await expect(()=>inTx(reader,async()=>{await bind(reader,"north");await reader.query("UPDATE hd.ticket SET body='x'");}),"42501");
    await expect(()=>inTx(reader,async()=>{await bind(reader,"north");await reader.query("DELETE FROM hd.ticket");}),"42501");
  });
  await test("RLS-11","writer missing context rejects insert",()=>expect(()=>writer.query("INSERT INTO hd.ticket VALUES ('north','missing','x')"),"42501"));
  await test("RLS-12","authorized writer inserts, updates, deletes own row",()=>inTx(writer,async()=>{
    await bind(writer,"north");
    assert.equal((await writer.query("INSERT INTO hd.ticket VALUES ('north','own','x')")).rowCount,1);
    assert.equal((await writer.query("UPDATE hd.ticket SET body='y' WHERE ticket_id='own'")).rowCount,1);
    assert.equal((await writer.query("DELETE FROM hd.ticket WHERE ticket_id='own'")).rowCount,1);
  }));
  await test("RLS-13","cross-tenant insertion rejects proposed new row",()=>expect(()=>inTx(writer,async()=>{await bind(writer,"north");await writer.query("INSERT INTO hd.ticket VALUES ('south','denied','x')");}),"42501"));
  await test("RLS-14","cross-tenant update and delete affect zero rows",()=>inTx(writer,async()=>{
    await bind(writer,"north");
    assert.equal((await writer.query("UPDATE hd.ticket SET body='x' WHERE tenant_id='south'")).rowCount,0);
    assert.equal((await writer.query("DELETE FROM hd.ticket WHERE tenant_id='south'")).rowCount,0);
  }));
  await test("RLS-15","WITH CHECK prevents ownership change",()=>expect(()=>inTx(writer,async()=>{await bind(writer,"north");await writer.query("UPDATE hd.ticket SET tenant_id='south',ticket_id='new-id' WHERE tenant_id='north'");}),"42501"));
  await test("RLS-16","TRUNCATE not granted",()=>expect(()=>writer.query("TRUNCATE hd.ticket"),"42501"));
  await test("RLS-17","runtime cannot disable RLS or become owner",async()=>{
    await expect(()=>writer.query("ALTER TABLE hd.ticket DISABLE ROW LEVEL SECURITY"),"42501");
    await expect(()=>writer.query("SET ROLE hd_owner"),"42501");
  });
  await test("RLS-18","forced owner sees no rows without applicable policy",async()=>{
    await bootstrap.query("SET ROLE hd_owner");try{await assertVisible(bootstrap,[]);}finally{await bootstrap.query("RESET ROLE");}
  });
  await test("RLS-19","bootstrap bypass demonstrates privileged boundary",()=>assertVisible(bootstrap,[...N,...S]));
  await test("RLS-20","fixed roles see only their independently assigned rows",async()=>{await assertVisible(north,N);await assertVisible(south,S);});
  await test("RLS-21","custom context does not extend fixed-role authority",()=>inTx(north,async()=>{await bind(north,"south");await assertVisible(north,N);}));
  await test("RLS-22","fixed role cannot switch to other tenant role",()=>expect(()=>north.query("SET ROLE hd_south"),"42501"));
  await test("RLS-23","fixed role rejects cross-tenant insert",()=>expect(()=>north.query("INSERT INTO hd.ticket VALUES ('south','denied','x')"),"42501"));
  await test("RLS-24","fixed role rejects ownership change",()=>expect(()=>north.query("UPDATE hd.ticket SET tenant_id='south',ticket_id='new-id'"),"42501"));
  await test("RLS-25","fixed role permits ordinary own-tenant mutation",()=>inTx(south,async()=>{
    assert.equal((await south.query("INSERT INTO hd.ticket VALUES ('south','own','x')")).rowCount,1);
    assert.equal((await south.query("UPDATE hd.ticket SET body='y' WHERE ticket_id='own'")).rowCount,1);
    assert.equal((await south.query("DELETE FROM hd.ticket WHERE ticket_id='own'")).rowCount,1);
  }));
  pool=new Pool({...config("hd_reader"),max:1,idleTimeoutMillis:30000});
  let pid;
  const checkout=async fn=>{
    const c=await pool.connect();
    try {
      const here=(await c.query("SELECT pg_backend_pid() AS pid")).rows[0].pid;
      if(pid===undefined)pid=here;else assert.equal(here,pid);
      await fn(c);
    } finally {c.release();}
  };
  await test("RLS-26","actual pool checkout / commit / same-backend reuse",async()=>{
    await checkout(c=>inTx(c,async()=>{await bind(c,"north");await assertVisible(c,N);}));
    await checkout(async c=>{await assertVisible(c,[]);await inTx(c,async()=>{await bind(c,"south");await assertVisible(c,S);});await assertVisible(c,[]);});
  });
  await test("RLS-27","explicit rollback clears local context on reused backend",async()=>{
    await checkout(async c=>{await c.query("BEGIN");await bind(c,"north");await assertVisible(c,N);await c.query("ROLLBACK");});
    await checkout(c=>assertVisible(c,[]));
  });
  await test("RLS-28","SQL error rollback clears local context",async()=>{
    await checkout(c=>expect(()=>inTx(c,async()=>{await bind(c,"south");await assertVisible(c,S);await c.query("SELECT 1/0");}),"22012"));
    await checkout(c=>assertVisible(c,[]));
  });
  await test("RLS-29","stale session setting survives local transaction; explicit reset required",async()=>{
    await checkout(async c=>{await bind(c,"north",false);await inTx(c,async()=>{await bind(c,"south");await assertVisible(c,S);});await assertVisible(c,N);});
    await checkout(async c=>{await c.query("RESET harbordesk.tenant_id");await assertVisible(c,[]);});
  });
  await test("RLS-30","revoked SELECT takes effect on existing idle connection",async()=>{
    await bootstrap.query("REVOKE SELECT ON hd.ticket FROM hd_reader");
    try{await expect(()=>reader.query("SELECT * FROM hd.ticket"),"42501");}
    finally{await bootstrap.query("GRANT SELECT ON hd.ticket TO hd_reader");}
    await inTx(reader,async()=>{await bind(reader,"north");await assertVisible(reader,N);});
  });
  await test("RLS-31","checkout clears stale session context before validated tenant bind",async()=>{
    await checkout(c=>bind(c,"north",false));
    await checkout(async c=>{
      await c.query("RESET harbordesk.tenant_id");
      await assertVisible(c,[]);
      await inTx(c,async()=>{
        await bind(c,"south");await assertVisible(c,S);
      });
      await assertVisible(c,[]);
    });
  });
  await test("RLS-32","parallel pooled backend transactions remain scoped",async()=>{
    const concurrent=new Pool({...config("hd_reader"),max:2});
    let a,b;
    try{
      [a,b]=await Promise.all([concurrent.connect(),concurrent.connect()]);
      const pidOf=async c=>(await c.query("SELECT pg_backend_pid() AS pid")).rows[0].pid;
      assert.notEqual(await pidOf(a),await pidOf(b));
      await Promise.all([a.query("BEGIN"),b.query("BEGIN")]);
      await Promise.all([bind(a,"north"),bind(b,"south")]);
      await Promise.all([assertVisible(a,N),assertVisible(b,S)]);
      await Promise.all([a.query("ROLLBACK"),b.query("COMMIT")]);
      await Promise.all([assertVisible(a,[]),assertVisible(b,[])]);
    }finally{
      if(a)a.release(true);
      if(b)b.release(true);
      await concurrent.end();
    }
  });
  await test("RLS-33","wrong login password is rejected by server",async()=>{
    const c=new Client({...config("hd_north"),password:"invalid-fixture-password"});
    try{await expect(()=>c.connect(),"28P01");}
    finally{await c.end();}
  });
  await test("RLS-34","row_security off is not a bypass for runtime role",async()=>{
    await expect(()=>inTx(reader,async()=>{
      await bind(reader,"north");
      await reader.query("SET LOCAL row_security=off");
      await reader.query("SELECT * FROM hd.ticket");
    }),"42501");
  });
  await test("RLS-35","fixed-role cross-tenant UPDATE and DELETE affect zero rows",async()=>{
    assert.equal((await north.query("UPDATE hd.ticket SET body='x' WHERE tenant_id='south'")).rowCount,0);
    assert.equal((await north.query("DELETE FROM hd.ticket WHERE tenant_id='south'")).rowCount,0);
  });
  await test("RLS-36","final synthetic identifiers and bodies unchanged",async()=>{
    await assertVisible(bootstrap,[...N,...S]);
    assert.deepEqual((await bootstrap.query(
      "SELECT body FROM hd.ticket ORDER BY tenant_id"
    )).rows,[{body:"North synthetic ticket"},{body:"South synthetic ticket"}]);
  });
  console.log(`RESULT ${passed}/36 PASS`);
} finally {
  if(pool)await pool.end();
  await Promise.all(clients.map(c=>c.end()));
}
