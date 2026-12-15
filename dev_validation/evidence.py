"""DEV evidence and scheduling primitives; not an authorization mechanism."""
import hashlib, json, os, tempfile, re
from pathlib import Path

def validate(root, records, required):
    root = Path(root).resolve()
    if not required or not records:
        raise ValueError("empty evidence")
    seen = set()
    for r in records:
        p = (root / r["path"]).resolve()
        if not p.is_relative_to(root) or not p.is_file():
            raise ValueError("invalid evidence path")
        if r["id"] in seen or not re.fullmatch("[0-9a-f]{64}", r["sha256"]):
            raise ValueError("invalid evidence identity")
        if hashlib.sha256(p.read_bytes()).hexdigest() != r["sha256"]:
            raise ValueError("hash mismatch")
        seen.add(r["id"])
    if not set(required) <= seen:
        raise ValueError("missing evidence")
    return True

def eligible(task, tasks, fingerprint, now):
    if any(tasks.get(d, {}).get("state") != "verified" for d in task["dependencies"]):
        return False
    # Do not schedule unresolved or unknown states, even on changed inputs.
    # Recovery must reconcile the earlier attempt before making it pending.
    # Eligibility is not execution authorization or an atomic claim.
    if task.get("state") not in ("pending", "failed", "verified", "blocked"):
        return False
    if task["fingerprint"] != fingerprint:
        return True
    if task["state"] in ("verified", "blocked"):
        return False
    return now >= task.get("retry_after", 0)

def retry_after(now, attempts):
    return now + min(3600, 60 * 2 ** min(6, max(0, attempts-1)))

def save(path, state):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(state, f, sort_keys=True, allow_nan=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
        # A successful return must also persist the directory entry on Linux.
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
