from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from .config import get_settings
from .oauth import build_auth_url, verify_state, exchange_code_for_tokens
from .storage import save_tokens, list_tenants, delete_tenant_realm
from .qb_api import get_company_info

app = FastAPI(title="QBO Multi-tenant OAuth Demo")

# Allow local dev UIs
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ExchangeRequest(BaseModel):
    code: str
    realmId: str
    state: str


@app.get("/auth/start")
async def auth_start(tenant_id: str = Query(..., description="Your internal tenant/user id")):
    url = build_auth_url(tenant_id)
    return RedirectResponse(url)


@app.get("/quickbook/auth")
async def auth_callback(code: str, state: str, realmId: str):
    info = verify_state(state)
    if not info:
        raise HTTPException(status_code=400, detail="Invalid or expired state")

    tokens = await exchange_code_for_tokens(code, realmId)
    tenant_id = info['tenant_id']
    save_tokens(tenant_id, realmId, tokens)

    # Redirect back to front-end or return JSON summary
    return JSONResponse({
        "message": "Connected",
        "tenant_id": tenant_id,
        "realm_id": realmId,
        "scopes": tokens.get('scope'),
        "expires_in": tokens.get('expires_in'),
    })


@app.post("/auth/exchange")
async def auth_exchange(payload: ExchangeRequest):
    """If your redirect URI points to a frontend (e.g., :5173),
    have it POST code/state/realmId here to complete server-side exchange."""
    info = verify_state(payload.state)
    if not info:
        raise HTTPException(status_code=400, detail="Invalid or expired state")
    tokens = await exchange_code_for_tokens(payload.code, payload.realmId)
    tenant_id = info['tenant_id']
    save_tokens(tenant_id, payload.realmId, tokens)
    return {
        "message": "Connected",
        "tenant_id": tenant_id,
        "realm_id": payload.realmId,
        "scopes": tokens.get('scope'),
        "expires_in": tokens.get('expires_in'),
    }


@app.get("/tenants")
async def tenants():
    return list_tenants()


@app.get("/qb/company-info")
async def company_info(tenant_id: str, realm_id: str):
    settings = get_settings()
    try:
        data = await get_company_info(settings.INTUIT_ENV, tenant_id, realm_id)
        return data
    except Exception as e:
        msg = str(e)
        if msg == "refresh_token_expired":
            # Provide a fresh auth URL for this tenant
            reconnect_url = build_auth_url(tenant_id)
            raise HTTPException(status_code=401, detail={
                "error": "refresh_token_expired",
                "action": "reauthorize",
                "auth_url": reconnect_url
            })
        raise HTTPException(status_code=400, detail=msg)


@app.delete("/tenants/{tenant_id}/{realm_id}")
async def delete_tokens(tenant_id: str, realm_id: str):
    removed = delete_tenant_realm(tenant_id, realm_id)
    return {"deleted": removed}


@app.get("/")
async def root():
    return {"status": "ok"}
