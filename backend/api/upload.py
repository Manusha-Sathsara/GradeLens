"""
Upload API Routes
Handles result sheet uploads and processing
"""
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from database.connection import get_db
from models.schemas import UploadResultsResponse, UploadWarning
from models.database_models import Student, Module, Result
from services.vision_parser import parse_result_sheet
from api.auth import require_admin
import os
import tempfile

router = APIRouter()

@router.post("/results", response_model=UploadResultsResponse, dependencies=[Depends(require_admin)])
async def upload_results(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """
    Upload result sheet image and extract grades
    
    Admin only endpoint
    """
    # Save uploaded file temporarily
    with tempfile.NamedTemporaryFile(delete=False, suffix=".png") as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    try:
        # Parse result sheet with OCR
        ocr_data = parse_result_sheet(tmp_path)
        
        module_code = ocr_data["module"]
        semester = ocr_data.get("semester", 1)
        results = ocr_data["results"]
        
        # Check if module exists
        module = db.query(Module).filter(Module.code == module_code).first()
        
        if not module:
            return UploadResultsResponse(
                success=False,
                module=module_code,
                saved=0,
                skipped=len(results),
                warnings=[UploadWarning(
                    index="",
                    reason=f"Module {module_code} not found. Please create it first."
                )],
                new_module=True
            )
        
        # Process results
        saved_count = 0
        skipped_count = 0
        warnings = []
        
        for result_item in results:
            index_number = result_item["index"]
            grade = result_item["grade"]
            
            # Check for invalid grades
            if grade == "INVALID":
                warnings.append(UploadWarning(
                    index=index_number,
                    grade=grade,
                    reason="Invalid or unrecognized grade"
                ))
                skipped_count += 1
                continue
            
            # Check if student is enrolled
            student = db.query(Student).filter(
                Student.index_number == index_number,
                Student.is_enrolled == True
            ).first()
            
            if not student:
                warnings.append(UploadWarning(
                    index=index_number,
                    grade=grade,
                    reason="Student not found in enrollment list"
                ))
                skipped_count += 1
                continue
            
            # Upsert result (handles repeats automatically)
            existing_result = db.query(Result).filter(
                Result.student_id == student.id,
                Result.module_id == module.id
            ).first()
            
            if existing_result:
                # Update existing result (repeat scenario)
                existing_result.grade = grade
                existing_result.semester = semester
            else:
                # Create new result
                new_result = Result(
                    student_id=student.id,
                    module_id=module.id,
                    grade=grade,
                    semester=semester
                )
                db.add(new_result)
            
            saved_count += 1
        
        db.commit()
        
        return UploadResultsResponse(
            success=True,
            module=module_code,
            saved=saved_count,
            skipped=skipped_count,
            warnings=warnings,
            new_module=False
        )
        
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        # Clean up temp file
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
