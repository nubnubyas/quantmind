"""Rehearse only in a newly allocated temporary directory with fake content."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256

with TemporaryDirectory() as sandbox:
    root = Path(sandbox)
    control = root / 'unrestricted'
    control.write_text('keep')
    inventory = {}
    for name in ('raw/page','normalized/snapshot','runs/input','runs/ledger','cache/item','backup/copy'):
        path = root / name
        path.parent.mkdir(exist_ok=True)
        path.write_text('synthetic ' + name)
        inventory[path] = sha256(path.read_bytes()).digest()
    for path, digest in inventory.items():
        assert path.is_relative_to(root) and not path.is_symlink()
        assert sha256(path.read_bytes()).digest() == digest
        path.unlink()
    assert [p for p in root.rglob('*') if p.is_file()] == [control]
    assert control.read_text() == 'keep'
    print('6 synthetic copies removed, independent control intact')
