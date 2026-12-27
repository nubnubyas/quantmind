"""Expand the frozen shorthand and compare exact logical records. Run from repo root."""
from pathlib import Path
import json
import hashlib
import pyarrow.parquet as pq

here = Path(__file__).parent
sheet = (here / 'worksheets.txt').read_bytes()
assert hashlib.sha256(sheet).hexdigest() == (here / 'freeze.sha256').read_text().split()[0]
lines = sheet.decode().splitlines()
keys = next(line.split() for line in lines if line.startswith('initial_cash '))
def stamp(x):
    return None if x == '-' else f'2025-{x[:2]}-{x[2:4]}T{x[4:6]}:{x[6:]}:00Z'

for case in ('etf-roll1-sma3', 'spot-roll1-hold'):
    base = Path('examples/research') / case
    expected = dict(ledger=[], decisions=[], orders=[], fills=[])
    orders = {}
    for i, line in enumerate(lines[lines.index('[' + case + ']')+1:], 1):
        if line.startswith('='):
            summary = dict(zip(keys, line.split()[1:], strict=True))
            for key in ('fills','closes'):
                summary[key] = int(summary[key])
            break
        time, tag, *fields = line.split()
        row = dict(event_id=i, time=stamp(time))
        if tag == 'L':
            row.update(zip('event cash units mark equity fees'.split(), fields, strict=True))
        else:
            number = int(fields.pop(0))
            if tag == 'D':
                session, eligible, target = fields
                orders[number] = dict(order_id=number, decision=stamp(time), eligible=stamp(eligible), target=target)
                row.update(session=stamp(session+'0000')[:10], observed=stamp(time))
            elif tag == 'O':
                row.update(status=fields[0], reason=fields[1] if len(fields)>1 else '')
            else:
                row.update(zip('quantity price fee notional'.split(), fields, strict=True))
            row.update(orders[number])
        expected[dict(L='ledger',D='decisions',O='orders',F='fills')[tag]].append(row)
    for name, rows in expected.items():
        actual = pq.read_table(base / (name+'.parquet')).to_pylist()
        for a,b in zip(rows,actual,strict=True):
            assert a == b, (a,b)
    assert json.loads((base/'summary.json').read_text()) == summary
    print(case, {k:len(v) for k,v in expected.items()}, len(summary), 'metrics matched')
