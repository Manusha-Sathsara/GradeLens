"""
GradeLens - University GPA Calculator & OCR System
FastAPI Backend Entry Point
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database.connection import test_connection
import os

# Create FastAPI app
app = FastAPI(
    title="GradeLens API",
    description="University GPA Calculator with OCR for Result Sheets",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js frontend
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Test database connection on startup
@app.on_event("startup")
async def startup_event():
    print("🚀 Starting GradeLens API...")
    test_connection()

@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "message": "GradeLens API is running",
        "version": "1.0.0",
        "status": "healthy"
    }

@app.get("/health")
async def health_check():
    """Detailed health check"""
    return {
        "status": "healthy",
        "database": "connected",
        "gemini_api": "configured" if os.getenv("GEMINI_API_KEY") else "not configured"
    }

# Import and include routers
from api import auth, modules, enrollment, upload, leaderboard, students

app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
app.include_router(modules.router, prefix="/api/modules", tags=["Modules"])
app.include_router(enrollment.router, prefix="/api/enrollment", tags=["Enrollment"])
app.include_router(upload.router, prefix="/api/upload", tags=["Upload"])
app.include_router(leaderboard.router, prefix="/api/gpa", tags=["GPA & Leaderboard"])
app.include_router(students.router, prefix="/api/students", tags=["Students"])

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
