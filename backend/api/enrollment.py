"""
Enrollment API Routes
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from database.connection import get_db
from models.schemas import EnrollmentUploadResponse, StudentResponse, StudentCreate
from models.database_models import Student
from services.enrollment_parser import parse_enrollment_file, extract_batch_year
from api.auth import require_admin
import os
import tempfile
from typing import List

router = APIRouter()

@router.post("/upload", response_model=EnrollmentUploadResponse, dependencies=[Depends(require_admin)])
async def upload_enrollment(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload student enrollment list (CSV/Excel/Image)
    
    Admin only endpoint
    """
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    try:
        # Parse enrollment file
        students_data = parse_enrollment_file(tmp_path)
        
        enrolled_count = 0
        duplicates = 0
        created_students = []
        
        for student_data in students_data:
            # Extract batch year from index number
            batch_year = extract_batch_year(student_data["index"])
            
            # Check if student already exists
            existing = db.query(Student).filter(
                Student.index_number == student_data["index"]
            ).first()
            
            if existing:
                # Update existing student
                existing.initials = student_data.get("initials", "")
                existing.full_name = student_data.get("name", "")
                existing.is_enrolled = True
                duplicates += 1
            else:
                # Create new student
                student = Student(
                    index_number=student_data["index"],
                    initials=student_data.get("initials", ""),
                    full_name=student_data.get("name", ""),
                    batch_year=batch_year,
                    is_enrolled=True
                )
                db.add(student)
                enrolled_count += 1
            
            db.commit()
        
        # Get all enrolled students for response
        enrolled_students = db.query(Student).filter(
            Student.is_enrolled == True
        ).limit(10).all()
        
        return EnrollmentUploadResponse(
            success=True,
            enrolled_count=enrolled_count,
            duplicates=duplicates,
            students=[StudentResponse.from_orm(s) for s in enrolled_students]
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

@router.get("/students", response_model=List[StudentResponse], dependencies=[Depends(require_admin)])
async def list_students(
    batch_year: int = None,
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List all enrolled students
    
    Admin only endpoint
    """
    query = db.query(Student).filter(Student.is_enrolled == True)
    
    if batch_year:
        query = query.filter(Student.batch_year == batch_year)
    
    students = query.offset(skip).limit(limit).all()
    return students

@router.put("/students/{student_id}", response_model=StudentResponse, dependencies=[Depends(require_admin)])
async def update_student(
    student_id: int,
    student_data: StudentCreate,
    db: Session = Depends(get_db)
):
    """
    Update student information
    
    Admin only endpoint
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    # Update fields
    student.index_number = student_data.index_number
    student.initials = student_data.initials
    student.full_name = student_data.full_name
    student.batch_year = student_data.batch_year
    student.is_enrolled = student_data.is_enrolled
    
    db.commit()
    db.refresh(student)
    
    return student

@router.delete("/students/{student_id}", dependencies=[Depends(require_admin)])
async def delete_student(
    student_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a student (or mark as unenrolled)
    
    Admin only endpoint
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    
    # Mark as unenrolled instead of deleting (to preserve historical data)
    student.is_enrolled = False
    db.commit()
    
    return {"message": "Student removed successfully"}

