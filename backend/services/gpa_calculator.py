"""
GPA Calculator Service
Calculates SGPA and CGPA using Sabaragamuwa University grading scale
"""
from sqlalchemy.orm import Session
from sqlalchemy import select
from models.database_models import Student, Result, Module
from typing import Dict, List

# Sabaragamuwa University Grading Scale
GRADE_POINTS = {
    "A+": 4.0, "A": 4.0, "A-": 3.7,
    "B+": 3.3, "B": 3.0, "B-": 2.7,
    "C+": 2.3, "C": 2.0, "C-": 1.7,
    "D+": 1.3, "D": 1.0,
    "E": 0.0, "AB": 0.0  # Fail and Absent
}

def calculate_gpa(db: Session, student_id: int) -> Dict:
    """
    Calculate SGPA and CGPA for a student
    
    Args:
        db: Database session
        student_id: Student ID
        
    Returns:
        Dictionary with CGPA, SGPA by semester, and total credits
    """
    # Fetch student
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise ValueError(f"Student with ID {student_id} not found")
    
    # Fetch all results with module credits
    results = db.query(Result, Module).join(
        Module, Result.module_id == Module.id
    ).filter(Result.student_id == student_id).all()
    
    if not results:
        return {
            "index_number": student.index_number,
            "full_name": student.full_name,
            "cgpa": 0.0,
            "total_credits": 0.0,
            "sgpa_by_semester": []
        }
    
    # Calculate CGPA
    total_points = 0.0
    total_credits = 0.0
    
    for result, module in results:
        grade_point = GRADE_POINTS.get(result.grade, 0.0)
        total_points += grade_point * module.credits
        total_credits += module.credits
    
    cgpa = round(total_points / total_credits, 2) if total_credits > 0 else 0.0
    
    # Calculate SGPA per semester
    semesters = set(result.semester for result, _ in results)
    sgpa_list = []
    
    for semester in sorted(semesters):
        sem_results = [(r, m) for r, m in results if r.semester == semester]
        sem_points = sum(
            GRADE_POINTS.get(r.grade, 0.0) * m.credits 
            for r, m in sem_results
        )
        sem_credits = sum(m.credits for _, m in sem_results)
        sgpa = round(sem_points / sem_credits, 2) if sem_credits > 0 else 0.0
        
        sgpa_list.append({
            "semester": semester,
            "sgpa": sgpa,
            "credits": sem_credits
        })
    
    return {
        "index_number": student.index_number,
        "full_name": student.full_name,
        "cgpa": cgpa,
        "total_credits": total_credits,
        "sgpa_by_semester": sgpa_list
    }

def get_leaderboard(db: Session, batch_year: int = None, limit: int = 100) -> List[Dict]:
    """
    Get leaderboard of students ranked by CGPA
    
    Args:
        db: Database session
        batch_year: Optional filter by batch year
        limit: Maximum number of students to return
        
    Returns:
        List of students with rank, index number, and CGPA
    """
    # Get all enrolled students
    query = db.query(Student).filter(Student.is_enrolled == True)
    
    if batch_year:
        query = query.filter(Student.batch_year == batch_year)
    
    students = query.all()
    
    # Calculate GPA for each student
    leaderboard = []
    for student in students:
        try:
            gpa_data = calculate_gpa(db, student.id)
            if gpa_data["cgpa"] > 0:  # Only include students with results
                leaderboard.append({
                    "student_id": student.id,
                    "index_number": student.index_number,
                    "cgpa": gpa_data["cgpa"],
                    "total_credits": gpa_data["total_credits"]
                })
        except Exception:
            continue
    
    # Sort by CGPA descending
    leaderboard.sort(key=lambda x: x["cgpa"], reverse=True)
    
    # Add rank
    for i, entry in enumerate(leaderboard[:limit], 1):
        entry["rank"] = i
    
    return leaderboard[:limit]
