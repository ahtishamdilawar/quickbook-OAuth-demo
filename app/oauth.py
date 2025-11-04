import base64
import os
import secrets
import time
from typing import Dict, Optional

import httpx
from itsdangerous import URLSafeSerializer

from .config import get_settings

INTUIT_LOGIN_BASE = {
    'sandbox': 'https://appcenter.intuit.com/connect/oauth2',
    'production': 'https://appcenter.intuit.com/connect/oauth2',
}
INTUIT_TOKEN_BASE = {
    'sandbox': 'https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer',
    'production': 'https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer',
}

SCOPES = [
    'com.intuit.quickbooks.accounting',
    # add other scopes as needed e.g. openid profile email phone address
]


def _basic_auth_header(client_id: str, client_secret: str) -> str:
    token = f"{client_id}:{client_secret}".encode()
    return 'Basic ' + base64.b64encode(token).decode()


def build_auth_url(tenant_id: str) -> str:
    settings = get_settings()
    login_url = INTUIT_LOGIN_BASE.get(settings.INTUIT_ENV, INTUIT_LOGIN_BASE['sandbox'])

    # Create a signed state containing tenant + nonce
    s = URLSafeSerializer(settings.APP_SECRET)
    state_obj = {
        'tenant_id': tenant_id,
        'nonce': secrets.token_urlsafe(16),
        'ts': int(time.time()),
    }
    state = s.dumps(state_obj)

    params = {
        'client_id': settings.INTUIT_CLIENT_ID,
        'response_type': 'code',
        'scope': ' '.join(SCOPES),
        'redirect_uri': settings.INTUIT_REDIRECT_URI,
        'state': state,
    }

    # Build query
    from urllib.parse import urlencode
    return f"{login_url}?{urlencode(params)}"


def verify_state(state: str) -> Optional[Dict]:
    settings = get_settings()
    s = URLSafeSerializer(settings.APP_SECRET)
    try:
        obj = s.loads(state)
        # Optional: enforce TTL, e.g., 10 minutes
        if obj.get('ts', 0) < int(time.time()) - 600:
            return None
        return obj
    except Exception:
        return None


async def exchange_code_for_tokens(code: str, realm_id: str) -> Dict:
    settings = get_settings()
    token_url = INTUIT_TOKEN_BASE.get(settings.INTUIT_ENV, INTUIT_TOKEN_BASE['sandbox'])
    headers = {
        'Authorization': _basic_auth_header(settings.INTUIT_CLIENT_ID, settings.INTUIT_CLIENT_SECRET),
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    data = {
        'grant_type': 'authorization_code',
        'code': code,
        'redirect_uri': settings.INTUIT_REDIRECT_URI,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(token_url, data=data, headers=headers)
        resp.raise_for_status()
        payload = resp.json()
        payload['realm_id'] = realm_id
    return payload


async def refresh_tokens(refresh_token: str) -> Dict:
    settings = get_settings()
    token_url = INTUIT_TOKEN_BASE.get(settings.INTUIT_ENV, INTUIT_TOKEN_BASE['sandbox'])
    headers = {
        'Authorization': _basic_auth_header(settings.INTUIT_CLIENT_ID, settings.INTUIT_CLIENT_SECRET),
        'Content-Type': 'application/x-www-form-urlencoded'
    }
    data = {
        'grant_type': 'refresh_token',
        'refresh_token': refresh_token,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(token_url, data=data, headers=headers)
        resp.raise_for_status()
        return resp.json()
