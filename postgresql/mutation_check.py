"""Targeted defensive-policy changes; each uses a fresh private fixture."""
from pathlib import Path
import os, shutil, subprocess, tempfile, re, sys
base = Path(__file__).resolve().parent
source = (base / "setup.sql").read_text()
cases = [
    ("force_rls", "ALTER TABLE hd.ticket FORCE ROW LEVEL SECURITY;", "", "RLS-02"),
    ("shared_read", "CREATE POLICY shared_read ON hd.ticket FOR SELECT\n    TO hd_reader, hd_writer\n    USING (\n        tenant_id = NULLIF(\n            current_setting('harbordesk.tenant_id', true), ''\n        )\n    );", "CREATE POLICY shared_read ON hd.ticket FOR SELECT TO hd_reader, hd_writer USING (true);", "RLS-03"),
    ("reader_privilege", "GRANT SELECT ON hd.ticket TO hd_reader;", "GRANT SELECT, INSERT ON hd.ticket TO hd_reader;\nCREATE POLICY reader_insert ON hd.ticket FOR INSERT TO hd_reader WITH CHECK (true);", "RLS-09"),
    ("shared_insert_check", "CREATE POLICY shared_insert ON hd.ticket FOR INSERT TO hd_writer\n    WITH CHECK (\n        tenant_id = NULLIF(\n            current_setting('harbordesk.tenant_id', true), ''\n        )\n    );", "CREATE POLICY shared_insert ON hd.ticket FOR INSERT TO hd_writer WITH CHECK (true);", "RLS-11"),
    ("fixed_north", "CREATE POLICY fixed_north ON hd.ticket FOR ALL TO hd_north\n    USING (tenant_id = 'north')", "CREATE POLICY fixed_north ON hd.ticket FOR ALL TO hd_north\n    USING (true)", "RLS-20"),
]
detected = 0
for label, old, new, expected in cases:
    assert source.count(old) == 1, label
    with tempfile.TemporaryDirectory(prefix="hd-policy-") as t:
        d = Path(t)
        for name in ("lab.mjs", "run_lab.sh", "package.json"):
            shutil.copy2(base / name, d / name)
        (d / "node_modules").symlink_to(base / "node_modules", target_is_directory=True)
        (d / "setup.sql").write_text(source.replace(old, new,1))
        r=subprocess.run(["bash",str(d/"run_lab.sh")],env=os.environ.copy(),
                         capture_output=True,text=True,timeout=45)
        log=r.stdout+r.stderr
        passed=re.findall(r"PASS (RLS-\d+):",log)
        next_id=f"RLS-{len(passed)+1:02d}"
        state="DETECTED" if r.returncode and "AssertionError" in log and next_id==expected else ("SURVIVED" if r.returncode==0 else "INCONCLUSIVE")
        detected+=state=="DETECTED"
        print(f"{label}: {state}, expected first failed check {expected}, observed {next_id}, exit={r.returncode}",flush=True)
        if state!="DETECTED": print(log,flush=True)
print(f"RESULT {detected}/{len(cases)} targeted policy mutations detected")
sys.exit(0 if detected==len(cases) else 1)
