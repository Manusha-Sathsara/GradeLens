"""
Student Management API Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from models.schemas import StudentListItem, StudentWithResults, StudentResultDetail, SGPAItem
from models.database_models import Student, Result, Module
from services.gpa_calculator import calculate_gpa, GRADE_POINTS
from typing import List

router = APIRouter()

@router.get("/", response_model=List[StudentListItem])
async def list_students(
    sort_by: str = "index",  # index, name, gpa
    order: str = "asc",  # asc, desc
    batch_year: int = None,
    db: Session = Depends(get_db)
):
    """
    List all enrolled students with GPA
    
    Supports sorting by: index, name, gpa
    """
    # Get all enrolled students
    query = db.query(Student).filter(Student.is_enrolled == True)
    
    if batch_year:
        query = query.filter(Student.batch_year == batch_year)
    
    students = query.all()
    
    # Build student list with GPA
    student_list = []
    for student in students:
        try:
            gpa_data = calculate_gpa(db, student.id)
            student_list.append(StudentListItem(
                id=student.id,
                index_number=student.index_number,
                initials=student.initials,
                full_name=student.full_name,
                batch_year=student.batch_year,
                cgpa=gpa_data["cgpa"],
                total_credits=gpa_data["total_credits"]
            ))
        except Exception:
            # Include students without results with 0.0 GPA
            student_list.append(StudentListItem(
                id=student.id,
                index_number=student.index_number,
                initials=student.initials,
                full_name=student.full_name,
                batch_year=student.batch_year,
                cgpa=0.0,
                total_credits=0.0
            ))
    
    # Sort students
    if sort_by == "name":
        student_list.sort(
            key=lambda x: (x.full_name or x.initials or x.index_number).lower(),
            reverse=(order == "desc")
        )
    elif sort_by == "gpa":
        student_list.sort(
            key=lambda x: x.cgpa,
            reverse=(order == "desc")
        )
    else:  # index
        student_list.sort(
            key=lambda x: x.index_number,
            reverse=(order == "desc")
        )
    
    return student_list

@router.get("/{index_number}/results", response_model=StudentWithResults)
async def get_student_results(
    index_number: str,
    sort_by: str = "module",  # module, grade, semester
    order: str = "asc",  # asc, desc
    db: Session = Depends(get_db)
):
    """
    Get student with all results and GPA
    
    Supports sorting by: module, grade, semester
    """
    # Find student
    student = db.query(Student).filter(
        Student.index_number == index_number
    ).first()
    
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    # Get GPA data
    gpa_data = calculate_gpa(db, student.id)
    
    # Fetch all results with module details
    results = db.query(Result, Module).join(
        Module, Result.module_id == Module.id
    ).filter(Result.student_id == student.id).all()
    
    # Build result details
    result_details = []
    for result, module in results:
        grade_point = GRADE_POINTS.get(result.grade, 0.0)
        result_details.append(StudentResultDetail(
            module_code=module.code,
            module_name=module.name,
            credits=module.credits,
            grade=result.grade,
            semester=result.semester,
            grade_point=grade_point
        ))
    
    # Sort results
    if sort_by == "grade":
        grade_order = {"A+": 0, "A": 1, "A-": 2, "B+": 3, "B": 4, "B-": 5,
                      "C+": 6, "C": 7, "C-": 8, "D+": 9, "D": 10, "E": 11, "AB": 12}
        result_details.sort(
            key=lambda x: grade_order.get(x.grade, 99),
            reverse=(order == "desc")
        )
    elif sort_by == "semester":
        result_details.sort(
            key=lambda x: x.semester,
            reverse=(order == "desc")
        )
    else:  # module
        result_details.sort(
            key=lambda x: x.module_code,
            reverse=(order == "desc")
        )
    
    return StudentWithResults(
        index_number=student.index_number,
        initials=student.initials,
        full_name=student.full_name,
        batch_year=student.batch_year,
        cgpa=gpa_data["cgpa"],
        total_credits=gpa_data["total_credits"],
        results=result_details,
        sgpa_by_semester=[SGPAItem(**item) for item in gpa_data["sgpa_by_semester"]]
    )
