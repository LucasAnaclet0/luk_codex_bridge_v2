"""DEV-only cooperative CAS and pinned evidence manifest."""
import fcntl, hashlib, json
from pathlib import Path
from evidence import save, validate

def digest(data):
    return hashlib.sha256(data).hexdigest()

def fingerprint(inputs, dependencies):
    return digest(json.dumps([inputs, dependencies], sort_keys=True, allow_nan=False, separators=(',', ':')).encode())

def verify(root, records, manifest, trusted_digest):
    if fingerprint(manifest, {}) != trusted_digest:
        raise ValueError('untrusted manifest')
    if sorted(records, key=lambda r:r['id']) != sorted(manifest, key=lambda r:r['id']):
        raise ValueError('manifest mismatch')
    return validate(root, records, [r['id'] for r in manifest])

def compare_and_save(path, expected, state):
    path = Path(path)
    with open(str(path)+'.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        current = digest(path.read_bytes()) if path.exists() else None
        if current != expected:
            raise ValueError('stale state')
        save(path, state)
        return digest(path.read_bytes())
