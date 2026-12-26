# VS Code mein setup (step by step)

## 1. Pehle ye install karein (ek baar)
| Cheez | Version | Link |
|---|---|---|
| Python | 3.11 ya naya (Windows par install karte time **"Add to PATH"** tick karein) | python.org |
| Node.js | 20 ya naya | nodejs.org |
| Docker Desktop | database ke liye (sabse aasan) | docker.com |
| VS Code | | code.visualstudio.com |

> Docker nahi chahiye to PostgreSQL 14+ khud install karein aur niche "Bina Docker ke" dekhein.

## 2. Project kholein
Zip ko unzip karein → VS Code mein **File → Open Folder** → `twiggy-genie` folder chunein.
Jab VS Code "Install recommended extensions?" puche to **Install** dabayein.

## 3. Setup chalayein (sirf ek baar)
VS Code mein **Terminal → New Terminal** kholein, phir:

* **Windows:** `setup.bat`
* **Mac / Linux:** `bash setup.sh`

Ye apne aap: Python virtual environment banata hai, packages install karta hai, `.env` banata hai, database chalata hai (Docker se), tables banata hai aur dataset (120 restaurants, 3,000 dishes) load karta hai. 3-5 minute lagte hain.

## 4. App chalayein
**Terminal → Run Task → "Start everything"**. Do terminal khulenge (backend aur frontend).
Phir browser mein kholein: **http://localhost:5173**

(Ya haath se: ek terminal mein `.venv\Scripts\python -m uvicorn backend.app.main:app --port 8000` (Mac/Linux: `.venv/bin/python ...`), dusre mein `cd frontend` aur `npm run dev`.)

## 5. Istemal
1. **Sign up** karein: diet, allergies, city aur **delivery address** daalein (address ke bina order nahi hota).
2. **Ask Genie** mein likhein: `something spicy under 300 within 30 minutes`.
3. **Add** dabayein → **Review order** → dialog mein **Yes, place order**.
4. Order tracking page par status apne aap badalta hai (~2 minute mein Delivered).

Backend API docs: http://localhost:8000/docs

## 6. Test aur evaluation
* **Run Task → "Run tests"** (45 tests).
* Backend chalte hue **Run Task → "Run evaluations"**. Report `evaluations/results/final_report.md` mein banti hai.

## 7. Dusre AI assistant se jodna (MCP)
1. Admin login (`/admin/login`, email/password `.env` mein `ADMIN_EMAIL` / `ADMIN_PASSWORD`) → **MCP Management → Generate token** (customer account chuno). Customers token khud nahi bana sakte.
2. MCP Inspector: `npx @modelcontextprotocol/inspector` → Transport **Streamable HTTP**, URL `http://localhost:8000/mcp`, header `Authorization: Bearer <token>`.
3. Claude Desktop / Cursor config README.md mein hai.

## 8. Dish ki real photos
App browser mein Wikimedia se photos khud laata hai (internet chahiye). Kisi dish ki apni photo lagani ho to `frontend/public/dishes/` mein `masala-dosa.jpg` jaise naam se rakh dein.

## 9. LLM (optional)
Bina key ke rule-based Genie chalta hai. Asli LLM ke liye `.env` mein `LLM_API_KEY` aur `LLM_MODEL` bharein (koi bhi OpenAI-compatible provider), phir backend restart karein.

## Bina Docker ke
1. PostgreSQL mein database banayein: `createdb twiggy` aur `createdb twiggy_test` (user/password `twiggy`/`twiggy`, ya `.env` ka `DATABASE_URL` apne hisaab se badlein).
2. Phir `setup.bat` / `bash setup.sh` chalayein.

## Dikkat aaye to
| Problem | Solution |
|---|---|
| `python` not found | Python dobara install karein, "Add to PATH" tick karke, VS Code restart karein |
| `connection refused` port 5432 | Docker Desktop chalu karein, phir `docker compose up -d db` |
| Port 8000 / 5173 busy | Dusra program band karein, ya `--port 8001` use karein (aur `frontend/vite.config.ts` ka proxy badlein) |
| Chat mein "Cannot reach the server" | Backend terminal chalu hai ya nahi dekhein |
| Settings badli par asar nahi | `.env` badalne ke baad backend restart karein |
| Setup dobara chalana | Safe hai, kuch delete nahi hota |


## Naya (OpenAI + images)
* **LLM (optional):** `.env` me `OPENAI_API_KEY=...` aur `OPENAI_MODEL=gpt-4o-mini` daaliye. Key khaali ho to rule-based Genie chalta hai. Key kabhi commit/share mat kijiye.
* **Dish images:** `frontend/public/dishes/` me 47 AI-generated images hain; naya map banane ke liye `python scripts/build_dish_image_map.py`.
* **Browser test:** `cd frontend && npm run build && npx vite preview --port 4173`, phir `python scripts/e2e_smoke.py`.
* **Deploy:** repo GitHub par push karke Render Blueprint (`render.yaml`) aur Vercel (root `frontend/`, `VITE_API_URL`=Render URL) se connect kijiye.

* **Update ke baad:** `alembic -c backend/alembic.ini upgrade head` (setup script ye khud chalata hai) naya `mcp_tokens` table banata hai. Browser tests: `python scripts/e2e_smoke.py` aur `python scripts/e2e_features.py`.
