# Deployment Guide — StyleSphere (Free Hosting)

This guide deploys the app to a **free** host. The app is a standard Flask +
SQLAlchemy project, so any Python PaaS works. Because the free database options
differ, two recommended paths are covered:

| Option | Best for | Database persistence |
|---|---|---|
| **PythonAnywhere** | Long-lived demo, SQLite data survives restarts | Yes (persistent filesystem) |
| **Render** | Quickest deploy, most popular | Partial — SQLite file is wiped on redeploy/restart |

> The app ships with SQLite support (`DATABASE_URL=sqlite:///stylesphere.db`),
> so **no MySQL server is needed** for a free deployment. MySQL can be added
> later if you upgrade to a paid host.

---

## 0. One-time code change needed for production

`run.py` uses Flask's development server (`app.run(debug=True)`), which is not
suitable for production. You do **not** need to change the code — just add a
WSGI server dependency and let the host run it:

```bash
pip install gunicorn
pip freeze > requirements.txt   # or manually add: gunicorn==22.0.0
```

Then in your host's start command use:

```
gunicorn run:app
```

(`run.py` already exposes `app = create_app()` at module level — no changes
needed. `debug=True` only applies when run directly.)

---

## Option A — PythonAnywhere (recommended: free + persistent)

Free tier gives you a persistent filesystem, so the SQLite database and
uploaded product images survive restarts.

### Steps

1. **Create account** at https://www.pythonanywhere.com and log in.

2. **Open a Bash console** ("Consoles" tab → "Bash") and clone/copy the project:

   ```bash
   # Easiest: upload a ZIP of this folder via the "Files" tab,
   # then in the console:
   unzip stylesphere.zip -d ~/stylesphere
   cd ~/stylesphere
   ```

   Or push the repo to GitHub and clone it:
   ```bash
   git clone https://github.com/YOUR_USER/stylesphere.git ~/stylesphere
   cd ~/stylesphere
   ```

3. **Create a virtualenv and install dependencies:**

   ```bash
   mkvirtualenv --python=python3.11 stylesphere-venv
   workon stylesphere-venv
   pip install -r requirements.txt
   ```

4. **Set environment variables** (create `~/stylesphere/.env`):

   ```
   DATABASE_URL=sqlite:///stylesphere.db
   SECRET_KEY=<a-long-random-string>
   ```

   Generate a secret with: `python -c "import secrets; print(secrets.token_hex(32))"`

5. **Initialize the database (one time):**

   ```bash
   python init_db.py --sqlite
   ```

   This creates `stylesphere.db` with admin/customer accounts and seed data.

6. **Create the web app:**
   - "Web" tab → "Add a new web app" → **Manual configuration** →
     **Python 3.11** (or latest).
   - In the WSGI configuration file (`/var/www/<yourusername>_pythonanywhere_com_wsgi.py`)
     replace everything with:

   ```python
   import os, sys
   project_home = '/home/YOUR_USERNAME/stylesphere'
   if project_home not in sys.path:
       sys.path.insert(0, project_home)
   os.chdir(project_home)
   from dotenv import load_dotenv
   load_dotenv(os.path.join(project_home, '.env'))
   from run import app as application
   ```

   - On the Web tab, set **Virtualenv** to `stylesphere-venv`.
   - Click **Reload**.

7. **Done** — visit `https://<yourusername>.pythonanywhere.com`

   > Free tier note: the site sleeps if idle and the first request after a
   > while is slow. Custom domains are a paid feature, but the free
   *`*.pythonanywhere.com`* subdomain works out of the box.

---

## Option B — Render (quickest, but data resets on redeploy)

Free web services sleep after ~15 min of inactivity (cold starts ~30–60 s) and
have an **ephemeral filesystem** — the SQLite file and uploaded images are lost
on every redeploy/restart. Fine for a demo; for real data use Option A or add
MySQL later.

### Steps

1. Push this folder to a **GitHub** repo (make sure `.env` is NOT committed —
   it's already in `.gitignore`).

2. Go to https://render.com → sign up with GitHub → **New → Web Service** →
   select your repo.

3. Configure:

   | Setting | Value |
   |---|---|
   | Runtime | Python 3 |
   | Build Command | `pip install -r requirements.txt` |
   | Start Command | `gunicorn run:app` |
   | Instance Type | **Free** |

4. **Environment variables** (Render dashboard → Environment):

   ```
   DATABASE_URL=sqlite:///stylesphere.db
   SECRET_KEY=<a-long-random-string>
   PYTHON_VERSION=3.11.9
   ```

5. **Deploy.** After the first deploy, open **Shell** in the Render dashboard
   and seed the database once:

   ```bash
   python init_db.py --sqlite
   ```

   (Data resets on redeploy — re-run this command if you redeploy.)

6. Your site is live at `https://<service-name>.onrender.com`

### Optional: keep the demo data permanently on Render

Commit the seeded database into the repo so every deploy restores it:

```bash
# locally, with DATABASE_URL=sqlite:///stylesphere.db set:
python init_db.py --sqlite
git add stylesphere.db
# temporarily remove stylesphere.db from .gitignore, commit, re-add it
```

---

## Option C — Hugging Face Spaces (free, good for demos)

Similar to Render: free CPU space, ephemeral disk unless you pay for
persistent storage — but you can commit the seeded SQLite file into the repo.

1. Create a Space at https://huggingface.co/new-space → SDK: **Docker** or
   **Gradio is not needed** — use "Blank" then add a `Dockerfile`, or simpler:
   use the **"Static"** no. Easiest path: SDK = **Docker** with:

   ```dockerfile
   FROM python:3.11-slim
   WORKDIR /app
   COPY requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt
   COPY . .
   CMD ["gunicorn", "run:app", "--bind", "0.0.0.0:7860"]
   ```

2. Set Space **Variables & Secrets**: `DATABASE_URL`, `SECRET_KEY`.
3. Seed `stylesphere.db` locally and commit it so it ships with the repo.

---

## Environment variables reference

| Variable | Required | Description |
|---|---|---|
| `DATABASE_URL` | recommended | Full SQLAlchemy URI, e.g. `sqlite:///stylesphere.db` |
| `SECRET_KEY` | yes | Random string for session signing |
| `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` / `DB_NAME` | only for MySQL | Ignored when `DATABASE_URL` is set |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | no | Seed admin credentials for `init_db.py` |

## Default login after seeding

- Admin panel: `https://<your-url>/admin` → `admin@stylesphere.com` / `Admin@123`
- Storefront customer: `customer@demo.com` / `Customer@123`

> **Change these passwords** on any publicly reachable deployment.

## Troubleshooting

- **500 error on first load** → database not initialized; run `python init_db.py --sqlite`.
- **`sqlite3.OperationalError: unable to open database file`** → the SQLite path
  must be writable; on hosts with ephemeral disks use an absolute path like
  `sqlite:////tmp/stylesphere.db` if needed.
- **Uploads lost after redeploy** → expected on ephemeral filesystems; seeded
  product images under `app/static/uploads/products/` are in the repo and are
  safe, but user-uploaded images are not.
- **Cold start delay** → free tiers sleep; the first request takes ~30–60 s.
