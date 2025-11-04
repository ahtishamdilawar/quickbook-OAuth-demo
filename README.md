# QuickBooks Online Multi-tenant OAuth (FastAPI)

This is a minimal FastAPI app to let multiple tenants connect their QuickBooks Online accounts. It handles:

- Intuit OAuth 2.0 authorization code flow
- State protection
- Token exchange and automatic refresh
- Storing tokens per-tenant per-realm in `data/tokens.json`
- Example call: Company Info

## Setup

1. Copy `.env.example` to `.env` and fill in:
   - INTUIT_CLIENT_ID
   - INTUIT_CLIENT_SECRET
   - INTUIT_REDIRECT_URI (must match app settings in Intuit Developer portal)
   - INTUIT_ENV (sandbox or production)
   - APP_SECRET (random long string)
   - BASE_URL (your API base)

2. Install dependencies.

3. Start the server.

## OAuth Flow

- Start: `GET /auth/start?tenant_id=YOUR_USER_OR_TENANT` -> redirects to Intuit
- Callback: Intuit redirects to `/quickbook/auth?code=...&state=...&realmId=...`
- The app exchanges the code, saves tokens under `tenant_id` + `realmId`

## Example API Calls

- List stored tenants/realms: `GET /tenants`
- Fetch company info: `GET /qb/company-info?tenant_id=...&realm_id=...`

## Notes

- Tokens are stored locally in `data/tokens.json` for demo/dev. Replace with a secure DB in production.
- Refresh token rotation is handled when responses provide new refresh tokens.
- CORS is open for local testing; restrict in production.
