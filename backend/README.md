# GradeLens Backend

FastAPI backend for the GradeLens GPA Calculator system.

## Setup

1. **Create virtual environment**:
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

2. **Install dependencies**:
```powershell
pip install -r requirements.txt
```

3. **Configure environment**:
- Copy `.env.example` to `.env`
- Update database credentials and API keys

4. **Initialize database**:
```powershell
python database/init_db.py
```

## Running the Server

```powershell
# Development mode (auto-reload)
uvicorn main:app --reload --port 8000

# Or use Python directly
python main.py
```

Server will run at: http://localhost:8000

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Project Structure

```
backend/
├── main.py                 # FastAPI app entry point
├── database/
│   ├── schema.sql          # Database schema
│   ├── connection.py       # DB connection
│   └── init_db.py          # DB initialization script
├── models/
│   ├── database_models.py  # SQLAlchemy ORM models
│   └── schemas.py          # Pydantic models
├── api/                    # API route handlers
├── services/               # Business logic
└── requirements.txt        # Python dependencies
```

## Default Admin Account

- **Username**: `admin`
- **Password**: `admin123`

⚠️ Change this in production!
