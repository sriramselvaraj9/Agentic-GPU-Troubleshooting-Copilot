# Free Deployment Guide (Vercel + Render + Neon + Upstash + Qdrant Cloud)

Deploy the entire GPU Copilot stack on free tiers with zero credit card required.

---

## 1. Free Databases (~5 minutes)

### A. PostgreSQL — Neon (Free, never expires)
1. Create a free project at https://neon.tech.
2. Copy the PostgreSQL connection string (`postgresql://user:pass@host/db?sslmode=require`).
3. Convert it for SQLAlchemy async (`asyncpg`):
   - Replace `postgresql://` with `postgresql+asyncpg://`
   - Replace `sslmode=require` with `ssl=require`

### B. Redis — Upstash (Free serverless)
1. Create a free Redis database at https://upstash.com.
2. Copy the `rediss://...` connection URL.

### C. Vector DB — Embedded Qdrant (Free, no credit card!)
Qdrant Cloud may request a payment method even for free clusters. To avoid that completely, simply skip Qdrant Cloud and set on Render:
```env
QDRANT_URL=:memory:
QDRANT_API_KEY=
```
*(Or use `QDRANT_URL=local:///tmp/qdrant_data` for local-disk persistence within a container lifetime. Documents uploaded via `/knowledge/upload` remain stored in Neon PostgreSQL and can be re-indexed after restarts.)*

---

## 2. Deploy Backend on Render (Free Web Service)

1. Go to https://render.com → **New → Web Service** (or **Blueprint** to load `render.yaml` automatically).
2. Connect GitHub repo `sriramselvaraj9/Agentic-GPU-Troubleshooting-Copilot`.
3. Configure (if using manual Web Service):
   - **Root Directory:** `backend`
   - **Runtime:** `Docker`
   - **Instance Type:** `Free`
   - **Health Check Path:** `/health`
   - *(Optional build arg)* `INSTALL_DEV=false`
4. Set Environment Variables:
   - `APP_ENV=production`
   - `PORT=8000`
   - `JWT_SECRET_KEY=<strong-random-string>`
   - `DATABASE_URL=<neon-asyncpg-url>`
   - `REDIS_URL=<upstash-rediss-url>`
   - `QDRANT_URL=<qdrant-cloud-url>`
   - `QDRANT_API_KEY=<qdrant-api-key>`
   - `CORS_ORIGINS=https://your-app.vercel.app` *(update after Step 3)*
   - `GPU_PROVIDER=simulated`
   - `EMBEDDING_PROVIDER=token_hash`
   - `LLM_PROVIDER=mock` *(or use free Groq below)*
5. *(Optional real free LLM via Groq)*:
   - Create a free API key at https://console.groq.com.
   - Set:
     ```env
     LLM_PROVIDER=openai_compatible
     LLM_BASE_URL=https://api.groq.com/openai/v1
     LLM_MODEL=llama-3.1-8b-instant
     LLM_API_KEY=<your-groq-key>
     ```
6. After the backend turns **Live**, run migrations and seed once (via Render Shell, or locally pointing `DATABASE_URL` / `QDRANT_URL` / `QDRANT_API_KEY` at your cloud services):
   ```bash
   alembic upgrade head
   SEED_DEMO_PASSWORD="<choose-a-password>" python -m app.scripts.seed
   ```
   *(If seeding from Render Shell where `/data` isn't mounted, demo users, 6 simulated GPUs, and 3 sample workloads/incidents are created; upload `data/sample_docs/*.md` from the **Knowledge Base** page in the UI, or run `seed` locally with `./data` present.)*

---

## 3. Deploy Frontend on Vercel (Free Hobby Tier)

1. Go to https://vercel.com → **Add New → Project** → import the same GitHub repo.
2. **Root Directory:** `frontend`
3. Add Environment Variables:
   ```env
   NEXT_PUBLIC_API_BASE_URL=https://<your-render-service>.onrender.com/api/v1
   NEXT_PUBLIC_BACKEND_ORIGIN=https://<your-render-service>.onrender.com
   ```
4. Click **Deploy**, then copy your `https://<your-app>.vercel.app` URL.

---

## 4. Final CORS Wiring

1. Go back to **Render → Environment** and set:
   ```env
   CORS_ORIGINS=https://<your-app>.vercel.app
   ```
2. Trigger a quick redeploy.
3. Open `https://<your-app>.vercel.app` and verify login works!

> **Note:** Render's free web service sleeps after ~15 minutes of inactivity and wakes up in ~30–50 seconds on the first request.
