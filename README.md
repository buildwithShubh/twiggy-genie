# Twiggy Genie 🍔

### AI-Powered Food Ordering Platform | MCP Server | Genie AI Agent

Twiggy Genie is an AI-powered food ordering platform that allows users to discover restaurants, explore menus, manage carts, and place orders through a conversational AI assistant.

It combines a **FastAPI backend, PostgreSQL database, Model Context Protocol (MCP) server, and React frontend** to provide an integrated food-ordering experience.

---

## ✨ Key Features

### 🤖 Genie AI Assistant
- Conversational food ordering.
- English and Hinglish understanding.
- Rule-based planner with optional LLM tool-calling.
- Streaming responses and tool execution traces.
- Voice input and text-to-speech support.
- Context-aware cart modifications.

### 🍕 Food Ordering
- 120 restaurants and 3,000 dishes from the provided dataset.
- Restaurant and dish search.
- Menu browsing and filtering.
- Shopping cart management.
- Order preview and confirmation.
- Order tracking and cancellation.
- Delivery estimates and order status updates.

### 🔐 Authentication & Security
- Customer registration and login.
- Secure password hashing.
- JWT-based authentication.
- Role-based access control.
- Admin-only APIs.
- Rate limiting.
- Order ownership validation.
- Diet, allergy and budget guardrails.
- Confirmation required before placing an order.

### 🛠️ Admin Dashboard
- Dashboard with business statistics.
- Order management and status updates.
- Customer management.
- Restaurant management.
- Dish management.
- MCP token generation and revocation.
- Analytics and system settings.

### 🔌 MCP Integration
- Streamable HTTP MCP server.
- Bearer-token authentication.
- Eight typed MCP tools.
- Integration support through MCP Inspector and `mcp-remote`.

**Available MCP Tools:**
1. `search_restaurants`
2. `get_menu`
3. `add_to_cart`
4. `view_cart`
5. `preview_order`
6. `place_order`
7. `track_order`
8. `cancel_order`

---

## 🧰 Tech Stack

| Component | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Backend | Python, FastAPI |
| Database | PostgreSQL |
| ORM & Migrations | SQLAlchemy, Alembic |
| AI Integration | OpenAI SDK, Rule-based Planner |
| AI Communication | Model Context Protocol (MCP) |
| Authentication | JWT, Argon2 |
| Testing | Pytest, Playwright |
| Deployment Configuration | Docker, Render, Vercel |

---

## 📁 Project Structure

```text
twiggy-genie/
│
├── agent/                  # Genie AI agent and planners
├── backend/                # FastAPI application
│   └── app/
│       ├── api/            # API routes
│       ├── auth/           # Authentication and security
│       ├── models/         # Database models
│       ├── schemas/        # Request/response schemas
│       └── services/       # Business logic
│
├── dataset/                # Restaurant and dish data
├── db/                     # Database initialization
├── evaluations/            # AI evaluation scenarios and reports
├── frontend/               # React frontend
├── mcp_server/              # MCP server and tools
├── scripts/                # Utility and E2E scripts
│
├── docker-compose.yml
├── Dockerfile
├── README.md
├── .env.example
└── requirements.txt
```

---

## ⚙️ Installation & Setup

### Prerequisites

Install the following:

- Python 3.11 or higher
- Node.js 20 or higher
- Docker Desktop
- Git

### 1. Clone the Repository

```bash
git clone  https://github.com/buildwithShubh/twiggy-genie.git
cd twiggy-genie
```

### 2. Configure Environment Variables

Copy the example environment file:

**Windows PowerShell:**

```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**

```bash
cp .env.example .env
```

Open `.env` and configure your own credentials.

Required configuration includes:

```env
DATABASE_URL=postgresql+psycopg://YOUR_USER:YOUR_PASSWORD@localhost:5433/YOUR_DATABASE
JWT_SECRET=YOUR_SECURE_RANDOM_SECRET
OPENAI_API_KEY=
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=YOUR_SECURE_ADMIN_PASSWORD

POSTGRES_USER=YOUR_USER
POSTGRES_PASSWORD=YOUR_PASSWORD
POSTGRES_DB=YOUR_DATABASE
```

Keep your actual `.env` file private. Never commit API keys, passwords or authentication tokens.

### 3. Start PostgreSQL

Make sure Docker Desktop is running.

```bash
docker compose up -d
```

PostgreSQL is exposed on:

```text
localhost:5433
```

### 4. Set Up Python Backend

Create a virtual environment:

**Windows:**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r backend/requirements-dev.txt
```

Run database migrations:

```bash
alembic -c backend/alembic.ini upgrade head
```

Import the restaurant and dish dataset:

```bash
python -m backend.app.services.dataset_import
```

Start the backend:

```bash
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 9000
```

Backend API:

```text
http://localhost:9000
```

Swagger documentation:

```text
http://localhost:9000/docs
```

### 5. Start the Frontend

Open another terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend:

```text
http://localhost:5173
```

---

## 🔑 Admin Dashboard

The administrator can access the dashboard at:

```text
http://localhost:5173/admin/login
```

The first administrator account is created using `ADMIN_EMAIL` and `ADMIN_PASSWORD` during application startup when the configured email is available.

Change the initial password after logging in.

**Admin capabilities:**
- View dashboard analytics.
- Manage orders and customers.
- Add, update and delete restaurants.
- Manage dishes and availability.
- Generate and revoke MCP tokens.
- View system information.

---

## 🔌 MCP Integration

Twiggy Genie exposes an MCP endpoint:

```text
http://localhost:9000/mcp
```

To inspect the MCP server, run:

```bash
npx @modelcontextprotocol/inspector
```

Choose:
- Transport: Streamable HTTP
- URL: `http://localhost:9000/mcp`
- Authentication: Bearer token

Generate an MCP token through the Admin Dashboard under **MCP Management**.

For Claude Desktop or other compatible clients, the `mcp-remote` bridge can be used.

---

## 🛡️ Safety & Guardrails

Twiggy Genie includes multiple safety mechanisms:

- Orders require a valid confirmation generated through order preview.
- Confirmation IDs are bound to the user and cart state.
- Diet and allergen constraints are checked by backend services.
- Budget limits require explicit user approval when applicable.
- Restaurant-provided text is treated as untrusted input.
- Users cannot access another customer's orders.
- Admin and customer authentication are separated.
- MCP tokens are restricted to MCP access and can be revoked.

---

## 🧪 Testing & Evaluation

Run backend tests:

```bash
python -m pytest -v
```

Run the evaluation framework:

```bash
python -m evaluations.run_evals
```

Build the frontend:

```bash
cd frontend
npm run build
```

Additional browser tests:

```bash
python scripts/e2e_smoke.py
python scripts/e2e_features.py
python scripts/e2e_admin.py
```

### Latest Recorded Evaluation Results

| Metric | Result |
|---|---:|
| Total scenarios | 56 |
| Passed | 56 |
| Failed | 0 |
| Task success rate | 100% |
| Constraint violations | 0 |

**Important:** These evaluation results were produced using the rule-based planner, not a live OpenAI model.

---

## 🚀 Deployment

Deployment configuration is provided for:

- Backend: Render
- Frontend: Vercel
- Database: PostgreSQL

Production deployment requires configuring environment variables, CORS origins, public API URLs, MCP allowed hosts and database credentials.

**Deployment has not yet been verified.** The provided configuration should be tested before treating the application as production-ready.

---

## ⚠️ Known Limitations

- Live OpenAI model integration has not been verified.
- Claude Desktop integration has not been tested.
- Real browser microphone and speech-engine accuracy have not been fully verified.
- Render/Vercel deployment has not been completed.
- Evaluation results reflect the rule-based planner.

---
 ## 🌐 Live Demo

🚀 **Try Twiggy Genie:** [Live Website](https://twiggy-genie-smoky-eight.vercel.app/)

🔗 **Backend API:** [API Server](https://twiggy-genie-api-00t2.onrender.com)

📚 **API Documentation:** [Swagger UI](https://twiggy-genie-api-00t2.onrender.com/docs)
## 👨‍💻 Author

**Shubham Gupta**

B.Tech – Computer Science & Engineering (AI/ML)

GitHub: [Shubham Gupta](https://github.com/buildwithShubh)

---
