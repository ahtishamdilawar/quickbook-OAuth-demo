from typing import Dict, Any, Optional
import time
import httpx

from .storage import get_tokens, save_tokens
from .oauth import refresh_tokens

QBO_BASE = {
    'sandbox': 'https://sandbox-quickbooks.api.intuit.com',
    'production': 'https://quickbooks.api.intuit.com',
}


async def _authorized_client(env: str, access_token: str) -> httpx.AsyncClient:
    base = QBO_BASE.get(env, QBO_BASE['sandbox'])
    headers = {
        'Authorization': f'Bearer {access_token}',
        'Accept': 'application/json'
    }
    return httpx.AsyncClient(base_url=base, headers=headers, timeout=30)


async def get_company_info(env: str, tenant_id: str, realm_id: str) -> Dict[str, Any]:
    tokens = get_tokens(tenant_id, realm_id)
    if not tokens:
        raise RuntimeError('No tokens for tenant/realm')

    access_token = tokens['access_token']
    refresh_token = tokens.get('refresh_token')
    expires_at = tokens.get('expires_at', 0)

    # Refresh if needed
    if int(time.time()) >= int(expires_at or 0) - 5 and refresh_token:
        try:
            new_tokens = await refresh_tokens(refresh_token)
        except httpx.HTTPStatusError as he:
            # Intuit returns 400 with error=invalid_grant when refresh token is expired or revoked
            try:
                err = he.response.json()
            except Exception:
                err = {"error": he.response.text if he.response is not None else str(he)}
            if he.response is not None and he.response.status_code == 400 and str(err.get("error", "")).lower() in {"invalid_grant", "invalid_request"}:
                # Surface a clear signal to the API layer
                raise RuntimeError("refresh_token_expired")
            raise
        # Preserve refresh_token rotation if returned
        combined = {**tokens, **new_tokens}
        save_tokens(tenant_id, realm_id, combined)
        access_token = combined['access_token']

    async with await _authorized_client(env, access_token) as client:
        # QBO V3 company info endpoint
        # realm_id in path as /v3/company/<realmId>/companyinfo/<realmId>
        url = f"/v3/company/{realm_id}/companyinfo/{realm_id}"
        resp = await client.get(url, headers={'Accept':'application/json'})
        if resp.status_code == 401 and refresh_token:
            # Attempt one refresh then retry
            try:
                new_tokens = await refresh_tokens(refresh_token)
            except httpx.HTTPStatusError as he:
                try:
                    err = he.response.json()
                except Exception:
                    err = {"error": he.response.text if he.response is not None else str(he)}
                if he.response is not None and he.response.status_code == 400 and str(err.get("error", "")).lower() in {"invalid_grant", "invalid_request"}:
                    raise RuntimeError("refresh_token_expired")
                raise
            combined = {**tokens, **new_tokens}
            save_tokens(tenant_id, realm_id, combined)
            async with await _authorized_client(env, combined['access_token']) as client2:
                resp = await client2.get(url, headers={'Accept':'application/json'})
        resp.raise_for_status()
        return resp.json()
