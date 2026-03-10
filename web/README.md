# WhatsApp Txt2Book Web Console

This Vite/React console bootstraps the Supabase JavaScript SDK with the temporary credentials declared in `../settings.ini` and now includes an admin view for quick database inspection.

## Quick start

1. `cd web`
2. `npm install`
3. `npm run dev` (or run `../run_web_console.bat`)

Override the baked-in credentials by dropping a `.env` file in this directory:

```
VITE_SUPABASE_URL=https://<your-project>.supabase.co
VITE_SUPABASE_ANON_KEY=anon-key
```

## Features

- Supabase client initialisation via `@supabase/supabase-js`
- Email/password auth helper for interactive testing
- Connection probe against the `test` table
- Admin console (Basic auth) backed by the FastAPI `/api/admin` endpoints for browsing, inserting, updating, and deleting table rows

## Admin console credentials

Admin Basic Auth credentials live in `settings.ini` (`[admin]` section). The default values shipped for local testing are:

- Username: `admin`
- Password: `test`

These credentials are required to call any of the `/api/admin/...` endpoints and to unlock the admin UI panel in the React console.

> NOTE: Rotate these credentials before deploying anywhere beyond development and consider replacing Basic Auth with a hardened scheme.

## Helper launch scripts

- Windows batch: `../run_web_console.bat`
- PowerShell: `powershell -ExecutionPolicy Bypass -File ..\run_web_console.ps1`

The PowerShell variant keeps all logic in PowerShell and can be easier to customise. Use an elevated prompt or the `-ExecutionPolicy Bypass` flag if your system blocks unsigned scripts.

Optional run_web_console.ps1 flags:
- `-InstallOnly` — install dependencies without starting Vite
- `-SkipLaunch` — prepare environment but skip `npm run dev`
