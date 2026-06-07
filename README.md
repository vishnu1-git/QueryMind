# 🧠 QueryMind

> **Safe, Natural Language to SQL Analytics Console**

QueryMind is a premium, state-of-the-art web application that bridges the gap between natural language questions and relational databases. By translating plain English questions into verified, optimized, and secure SQL queries, QueryMind enables users to explore and analyze data instantly and safely.

---

## ✨ Key Features

- **Natural Language to SQL (NL-to-SQL)**: Leveraging modern LLM providers (GPT-4o, Gemini, etc.) to translate complex queries seamlessly.
- **Strict Query Safety & Validation**: Driven by `sqlglot` to analyze syntax and execute queries under strict rules (strictly read-only `SELECT` statements, automated complexity estimation, and safety limits).
- **Interactive Schema Browser**: Explore connected databases, view table schemas, preview data, and examine relationships in real-time.
- **Unified Analytics Console**: Monitor query history, average execution times, cache hit rates, and database system health.
- **Smart Caching Layer**: Multi-tiered caching (Redis with InMemory fallback) to store generated queries and quicken response times.
- **Glassmorphism UI**: Beautiful, premium dark-mode interface with micro-animations and interactive data tables (with column sorting, search, pagination, and CSV export).

---

## 🛠️ Tech Stack

### Backend
- **Core Framework**: [FastAPI](https://fastapi.tiangolo.com/) (Python)
- **SQL Parser & Validator**: [sqlglot](https://github.com/tobymao/sqlglot)
- **Database Adapters**: SQLite, PostgreSQL (`asyncpg`), MySQL (`aiomysql`)
- **Caching**: Redis (`redis-py` with `fakeredis` fallback)
- **Authentication**: JWT (JSON Web Tokens) with `passlib` & `bcrypt`

### Frontend
- **Framework**: [React 19](https://react.dev/) + [Vite](https://vite.dev/)
- **Language**: TypeScript
- **Styling**: Sleek Vanilla CSS with customized HSL palettes and glassmorphism styling

---

## 📂 Project Structure

```text
QueryMind/
├── backend/                  # FastAPI Application
│   ├── app/
│   │   ├── auth/             # Authentication & User Management
│   │   ├── cache/            # Caching layer (Redis & InMemory fallback)
│   │   ├── database.py       # SQLite connection and system DB initialization
│   │   ├── db_adapters/      # Adapters for SQLite, Postgres, MySQL
│   │   ├── main.py           # Application Entrypoint
│   │   ├── models/           # Pydantic schemas & database models
│   │   ├── planner/          # Query complexity & safe limit planners
│   │   ├── routers/          # API endpoint routes
│   │   ├── services/         # LLM services (mock & LLM clients)
│   │   ├── utils/            # Helper scripts & DB seeders
│   │   └── validation/       # sqlglot-based query safety validators
│   ├── tests/                # Automated pytest suite
│   └── requirements.txt      # Python dependencies
│
├── frontend/                 # React SPA
│   ├── src/
│   │   ├── assets/           # Static assets and icons
│   │   ├── App.css           # Premium styling styles
│   │   ├── App.tsx           # Main application console and view manager
│   │   ├── index.css         # Styling system theme variables
│   │   └── main.tsx          # React bootstrap mount
│   ├── package.json          # Node scripts & dependencies
│   └── vite.config.ts        # Vite build configuration
│
└── shared_data/              # Directory for SQLite seed databases
```

---

## 🚀 Getting Started

### 1. Prerequisites
- **Python**: `3.10` or higher
- **Node.js**: `18.x` or higher
- **Git**

---

### 2. Backend Setup
1. Navigate to the `backend` directory:
   ```bash
   cd backend
   ```

2. Create a virtual environment and activate it:
   ```bash
   python -m venv venv
   # On Windows:
   .\venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```

3. Install the dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file in the `backend` directory:
   ```env
   PROJECT_NAME="QueryMind"
   SECRET_KEY="your-custom-jwt-secret-key"
   OPENAI_API_KEY="sk-your-openai-api-key"
   # Optional:
   GEMINI_API_KEY="your-gemini-api-key"
   REDIS_URL="redis://localhost:6379"
   ```

5. Run the FastAPI development server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   The backend API will start at [http://localhost:8000](http://localhost:8000) and API documentation will be available at [http://localhost:8000/docs](http://localhost:8000/docs).

---

### 3. Frontend Setup
1. Navigate to the `frontend` directory:
   ```bash
   cd ../frontend
   ```

2. Install npm packages:
   ```bash
   npm install
   ```

3. Start the Vite development server:
   ```bash
   npm run dev
   ```
   The frontend console will be live at [http://localhost:5173](http://localhost:5173).

---

## 🧪 Running Tests

To run the backend test suite:
```bash
cd backend
pytest
```

---

## 🛡️ Security & Read-Only Safety Details

QueryMind prioritizes safety when running generated SQL queries on your databases. It uses a **multi-stage validation pipeline**:
1. **Syntax Parser**: Analyzes SQL queries using `sqlglot` dialect parsing.
2. **Access Control**: Validates that the parsed query contains **strictly** read-only AST nodes (`SELECT` statements). Modifying statement nodes (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, etc.) are aggressively blocked.
3. **Limit Enforcer**: Dynamically injects an appropriate `LIMIT` clause (default: `100` rows) if it is missing, guarding against memory bloat.
4. **Complexity Estimator**: Estimates query complexity based on the number of joins, target columns, and active subqueries, refusing to execute queries that might hang or overload the system.
