"""Run the twenty shipped local teaching fixtures; no integration assurance."""
from pathlib import Path
import csv
import hashlib
import re
import subprocess
import sys

root = Path(__file__).resolve().parent
with (root / 'evidence' / 'V4G3_Local_Test_Index.csv').open(newline='') as f:
    index = list(csv.DictReader(f))
expected = {row['program'] for row in index}
actual = {p.name for p in (root / 'labs').glob('*.py')}
if actual != expected:
    sys.exit(f'Lab manifest mismatch: missing={expected-actual}; unexpected={actual-expected}')
total = 0
failures = []
for row in index:
    name = row['program']
    file = root / 'labs' / name
    if hashlib.sha256(file.read_bytes()).hexdigest() != row['sha256']:
        failures.append(f'{name}: hash mismatch')
        continue
    try:
        proc = subprocess.run([sys.executable, '-I', str(file)], cwd=root,
                              capture_output=True, text=True, timeout=120)
    except subprocess.TimeoutExpired:
        failures.append(f'{name}: timed out')
        continue
    log = proc.stdout + proc.stderr
    print(f'=== {name} ===', flush=True)
    print(log.rstrip(), flush=True)
    m = re.search(r'^Ran (\d+) tests? in ', log, re.M)
    if proc.returncode or not m or int(m.group(1)) != int(row['tests_passed']) or not re.search(r'^OK$', log, re.M):
        failures.append(f'{name}: result or expected test count mismatch')
    else:
        total += int(m.group(1))
print(f'RESULT: {total} passing local test methods, {len(index)-len(failures)}/{len(index)} programs matched')
if failures:
    print('\n'.join(failures), file=sys.stderr)
sys.exit(bool(failures))
