"""DEV checkpoint adapter; all writers must cooperate with CAS."""
import json
from pathlib import Path
from evidence_guard import digest, compare_and_save

class ProgressStore:
    def __init__(self, path):
        self.path = Path(path)
    def read(self):
        raw = self.path.read_bytes()
        return json.loads(raw), digest(raw)
    def write(self, state, expected):
        if not isinstance(state, dict) or not isinstance(state.get('tasks'), dict):
            raise ValueError('invalid checkpoint')
        return compare_and_save(self.path, expected, state)
