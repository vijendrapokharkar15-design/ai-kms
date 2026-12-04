# Deploying the demo (Neon + Streamlit Community Cloud)

Goal: a public link that shows your real data, costs nothing to browse, and cannot run up an OpenAI bill.
Run every command from `D:\Projects\ai-kms` in PowerShell, with Docker running.

## 1. Check that no secret was ever committed

```powershell
git log --all --oneline -- .env
git log --all --oneline -S "sk-"
```
- The first command must print **nothing** (`.env` was never committed).
- The second may only list commits that added `.env.example` or `.streamlit/secrets.toml.example`
  (placeholders like `sk-your-key-here`). If anything else appears, stop and ask before going public.

## 2. Create the Neon database

1. Sign up at https://neon.com (no card needed).
2. Create a project: **Postgres 16** (same as your Docker database), region close to you (Europe).
3. Open **Connect**, choose the **direct** (not pooled) connection string, and copy it. It looks like
   `postgresql://USER:PASSWORD@ep-xxxx.REGION.aws.neon.tech/neondb?sslmode=require`
4. In Neon's **SQL Editor**, run:
   ```sql
   CREATE EXTENSION IF NOT EXISTS vector;
   CREATE EXTENSION IF NOT EXISTS pgcrypto;
   ```

## 3. Copy your data to Neon

The Docker container has `pg_dump` and `pg_restore`, so nothing needs installing on Windows.
Replace `NEON_URL` with your connection string (keep the quotes).

```powershell
docker exec ai-kms-db pg_dump -U kms -d kms -Fc --no-owner --no-privileges -f /tmp/kms.dump
docker exec ai-kms-db pg_restore --no-owner --no-privileges -d "NEON_URL" /tmp/kms.dump
```
A few warnings about extensions already existing or comments on extensions are normal.
Errors about tables are not: if you see those, copy them and ask.

## 4. Check the copy, locally, before deploying

Point your local demo at Neon for a moment:
```powershell
$env:DATABASE_URL = "NEON_URL"
streamlit run demo/Home.py
```
The caption on the Home page must show the same counts as your local database
(81 knowledge sections, your errors, lessons and audit entries). Open the Record explorer and the
Error memory story to be sure. Then stop Streamlit (Ctrl + C) and switch back to local:
```powershell
Remove-Item Env:DATABASE_URL
```

## 5. Protect your OpenAI key

1. In the OpenAI dashboard, create a **separate API key** just for the demo.
2. Set a **monthly budget limit** for it (for example $5). This is the final safety net.

## 6. Decide repo visibility

- **Public** (recommended for a CV): GitHub repo > Settings > General > Danger zone > Change visibility.
- Private also works: Streamlit Cloud will ask for access to private repos.

## 7. Deploy on Streamlit Community Cloud

1. Go to https://share.streamlit.io and sign in with GitHub.
2. **Create app** > deploy from GitHub:
   - Repository: `vijendrapokharkar15-design/ai-kms`, branch `main`
   - Main file path: **`demo/Home.py`**
   - App URL: pick something readable, e.g. `ai-kms-vijendra`
3. **Advanced settings**:
   - Python version: **3.12**
   - Secrets: paste the contents of `.streamlit/secrets.toml.example` with your real values
     (Neon connection string, the demo OpenAI key, an access code you choose, `DEMO_DAILY_LIMIT = "50"`).
4. Deploy. The first build takes a few minutes.

## 8. Test the public app

- Home, Journey, Error memory and Record explorer show your real data.
- Ask > Replay works without any code.
- Ask > Live asks for the access code; a wrong code is refused; the right one unlocks it.
- One live question works, and the answer's `CTX-` snapshot appears in the Record explorer.

## Good to know

- **Sleeping:** free Streamlit apps sleep after about 12 hours without visitors. The next visitor clicks
  a button to wake it (about 30 seconds). Add "first load may take ~30 s" next to the link on your CV.
- **Neon scale-to-zero:** the first query after a quiet spell takes a few extra seconds. Normal.
- **Updating the public data later:** repeat step 3 with `pg_restore --clean --if-exists ...` to replace it.
- **Secrets** live only in Streamlit Cloud (App settings > Secrets) and your local `.env`. Never commit them.
