# Deploy Secure Assignment Submission System

## Quick Deploy (Render.com)

1. **Push code to GitHub** (if not already).

2. **Go to [render.com](https://render.com)** → Sign up → New → Web Service.

3. **Connect your GitHub repo**, select this project.

4. **Backend service:**
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn -w 1 -b 0.0.0.0:$PORT run:app`
   - **Add Environment Variables:**
     - `DATABASE_URL` – Your MySQL URL (e.g. from Railway, PlanetScale, or your own)
     - `SECRET_KEY` – Random string (e.g. `openssl rand -hex 32`)
     - `JWT_SECRET_KEY` – Random string
     - `AI_SERVICE_URL` – Set after deploying AI service (e.g. `https://assignment-ai.onrender.com/analyze`)

5. **AI service** (second Web Service):
   - Same repo
   - **Start Command:** `python -m ai_service.ai_app`
   - Set env var `AI_PORT=10000` (Render uses PORT; ai_app reads AI_PORT or defaults to 6000)
   - Copy the service URL and set `AI_SERVICE_URL` in the backend to `https://YOUR-AI-URL/analyze`

6. **Run seed** (one-time): Use Render Shell or local:
   ```bash
   DATABASE_URL="your-url" python -m backend.seed
   ```

7. **Open your app** at the URL Render gives you (e.g. `https://assignment-backend.onrender.com`).

---

## Railway

1. Go to [railway.app](https://railway.app) → New Project.
2. Add **MySQL** from the database options.
3. Add **GitHub Repo** → deploy.
4. Set **Start Command:** `gunicorn -w 1 -b 0.0.0.0:$PORT run:app`
5. Add `DATABASE_URL` from the MySQL service variables.
6. Add `SECRET_KEY`, `JWT_SECRET_KEY`, `AI_SERVICE_URL`.
7. Deploy AI service as a second service from the same repo (Start: `python -m ai_service.ai_app`).

---

## Local (served as web)

Run the backend so it serves both API and frontend:

```cmd
cd C:\Users\chitt\OneDrive\Desktop\Hackaton1
set DATABASE_URL=mysql+mysqlconnector://assignuser:Assign1234@127.0.0.1:3306/assignment_db
python -m backend.app
```

Then open **http://127.0.0.1:5000** in your browser.

In another terminal, run the AI service:

```cmd
python -m ai_service.ai_app
```
