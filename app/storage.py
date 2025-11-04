import json
import os
import time
import tempfile
from typing import Dict, Optional, Any
from threading import RLock

TOKENS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'tokens.json'))

_lock = RLock()


def _ensure_tokens_file():
    os.makedirs(os.path.dirname(TOKENS_PATH), exist_ok=True)
    if not os.path.exists(TOKENS_PATH):
        with open(TOKENS_PATH, 'w', encoding='utf-8') as f:
            f.write('{}')


def _atomic_write(path: str, data: str):
    dir_name = os.path.dirname(path)
    os.makedirs(dir_name, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix='tokens_', suffix='.json', dir=dir_name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, path)
    finally:
        try:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
        except Exception:
            pass


def _read_all() -> Dict[str, Any]:
    _ensure_tokens_file()
    with open(TOKENS_PATH, 'r', encoding='utf-8') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            # Recover with empty
            return {}


def _write_all(data: Dict[str, Any]):
    payload = json.dumps(data, indent=2, sort_keys=True)
    _atomic_write(TOKENS_PATH, payload)


def save_tokens(tenant_id: str, realm_id: str, tokens: Dict[str, Any]):
    """Persist tokens for a tenant + realm; computes expires_at if present."""
    with _lock:
        data = _read_all()
        tenants = data.setdefault(tenant_id, {})
        now = int(time.time())
        expires_in = tokens.get('expires_in')
        if expires_in:
            tokens['expires_at'] = now + int(expires_in) - 60  # refresh a minute early
        tenants[realm_id] = tokens
        data[tenant_id] = tenants
        _write_all(data)


def get_tokens(tenant_id: str, realm_id: str) -> Optional[Dict[str, Any]]:
    with _lock:
        data = _read_all()
        return data.get(tenant_id, {}).get(realm_id)


def list_tenants() -> Dict[str, Any]:
    with _lock:
        return _read_all()


def delete_tenant_realm(tenant_id: str, realm_id: str) -> bool:
    with _lock:
        data = _read_all()
        tenant = data.get(tenant_id)
        if not tenant:
            return False
        removed = tenant.pop(realm_id, None) is not None
        if not tenant:
            data.pop(tenant_id, None)
        _write_all(data)
        return removed
