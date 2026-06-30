"""
Leaderboard and GPA API Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from models.schemas import GPAResponse, LeaderboardResponse, LeaderboardItem
from services.gpa_calculator import calculate_gpa, get_leaderboard
from models.database_models import Student

router = APIRouter()

@router.get("/", response_model=LeaderboardResponse)
async def get_leaderboard_route(
    batch_year: int = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    Get student leaderboard ranked by CGPA
    
    Public endpoint
    """
    leaderboard_data = get_leaderboard(db, batch_year, limit)
    
    return LeaderboardResponse(
        leaderboard=[LeaderboardItem(**item) for item in leaderboard_data],
        total_students=len(leaderboard_data)
    )

@router.get("/{index_number}", response_model=GPAResponse)
async def get_student_gpa(
    index_number: str,
    db: Session = Depends(get_db)
):
    """
    Get GPA for a specific student by index number
    
    Public endpoint
    """
    # Find student
    student = db.query(Student).filter(
        Student.index_number == index_number
    ).first()
    
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    # Calculate GPA
    gpa_data = calculate_gpa(db, student.id)
    
    return GPAResponse(**gpa_data)
