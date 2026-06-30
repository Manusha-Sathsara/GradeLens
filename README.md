# GradeLens - University GPA Calculator & OCR System

A comprehensive web application for calculating GPAs from scanned student result sheets using AI-powered OCR.

## 🎯 Features

- **AI-Powered OCR**: Extract grades from scanned result sheets using Google Gemini Flash
- **Student Enrollment Management**: Upload and manage student enrollment lists
- **Automatic GPA Calculation**: Calculate SGPA and CGPA with Sabaragamuwa University grading scale
- **Repeat Handling**: Automatic grade replacement when students retake modules
- **Public Leaderboard**: Privacy-focused ranking system
- **Role-Based Access**: Separate admin and student portals
- **Mobile Responsive**: Works on all devices

## 🏗️ Tech Stack

### Backend
- **FastAPI** - High-performance Python web framework
- **PostgreSQL** - Robust relational database
- **SQLAlchemy** - ORM for database operations
- **Google Gemini Flash** - AI vision for OCR
- **JWT** - Secure authentication

### Frontend
- **Next.js 15** - React framework with App Router
- **TypeScript** - Type-safe development
- **Tailwind CSS** - Modern styling
- **NextAuth.js** - Authentication
- **Axios** - API client

## 📁 Project Structure

```
GradeLens/
├── backend/                # FastAPI backend
│   ├── main.py            # App entry point
│   ├── database/          # Database schema and connection
│   ├── models/            # SQLAlchemy & Pydantic models
│   ├── api/               # API route handlers
│   ├── services/          # Business logic (OCR, GPA calc)
│   └── requirements.txt   # Python dependencies
│
├── frontend/              # Next.js frontend
│   ├── app/               # App router pages
│   ├── components/        # React components
│   ├── lib/               # Utilities and configs
│   └── package.json       # Node dependencies
│
└── README.md             # This file
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 20+
- PostgreSQL 15+
- Google Gemini API key

### Backend Setup

```powershell
# Navigate to backend
cd backend

# Create virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt

# Configure environment (edit .env file)
# DATABASE_URL, GEMINI_API_KEY, JWT_SECRET

# Initialize database
psql -U postgres -d gradelens -f database/schema.sql

# Run server
uvicorn main:app --reload --port 8000
```

**Backend runs at**: http://localhost:8000

### Frontend Setup

```powershell
# Navigate to frontend
cd frontend

# Install dependencies
npm install

# Configure environment (edit .env.local)
# NEXT_PUBLIC_BACKEND_URL, NEXTAUTH_SECRET, NEXTAUTH_URL

# Run development server
npm run dev
```

**Frontend runs at**: http://localhost:3000

## 📊 Database Schema

### Tables

1. **users** - Admin and student accounts
2. **modules** - Course modules with credits
3. **students** - Student enrollment data
4. **results** - Grade records with upsert constraint

### Key Features

- **Composite Unique Index**: `(student_id, module_id)` prevents duplicate grades
- **Enrollment Validation**: Only enrolled students can receive results
- **Cascade Deletes**: Maintain referential integrity

## 🔐 Default Credentials

**Admin Account**:
- Username: `admin`
- Password: `admin123`

⚠️ **Change this immediately in production!**

## 📝 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | User login |
| POST | `/api/upload-enrollment` | Upload student list |
| POST | `/api/upload-results` | Upload result sheet |
| GET | `/api/modules` | List modules |
| GET | `/api/students/:index/gpa` | Get student GPA |
| GET | `/api/leaderboard` | Get rankings |

**Full API docs**: http://localhost:8000/docs

## 🎓 Grading Scale (Sabaragamuwa University)

| Grade | Points | Grade | Points |
|-------|--------|-------|--------|
| A+, A | 4.0 | C+ | 2.3 |
| A- | 3.7 | C | 2.0 |
| B+ | 3.3 | C- | 1.7 |
| B | 3.0 | D+ | 1.3 |
| B- | 2.7 | D | 1.0 |
| | | E, AB | 0.0 |

## 🔄 Workflow

1. **Admin uploads enrollment list** (CSV/Excel/Image)
2. **System validates and stores students**
3. **Admin uploads result sheets** (Image)
4. **AI extracts grades** using Gemini Vision
5. **System validates** against enrollment list
6. **Results saved** with automatic repeat handling
7. **GPA calculated** and leaderboard updated

## 🛠️ Development Status

✅ **Completed**:
- Database schema and models
- Backend API structure
- Frontend Next.js setup
- Environment configuration

🚧 **In Progress**:
- OCR vision parser
- Authentication system
- Admin dashboard
- Leaderboard UI

## 📄 License

MIT License - Free for educational use

## 👥 Contributors

Built for Sabaragamuwa University students

---

**Need help?** Check the setup guides in the project root.
