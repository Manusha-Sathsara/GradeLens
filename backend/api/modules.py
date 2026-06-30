"""
Modules API Routes
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database.connection import get_db
from models.schemas import ModuleCreate, ModuleResponse, ModuleWithResults, StudentResultItem
from models.database_models import Module, Result, Student
from api.auth import require_admin
from typing import List

router = APIRouter()

@router.get("/", response_model=List[ModuleResponse])
async def list_modules(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """List all modules"""
    try:
        modules = db.query(Module).offset(skip).limit(limit).all()
        print(f"✅ Found {len(modules)} modules")
        for m in modules:
            print(f"   Module: {m.code}, {m.name}, {m.credits}, {m.created_at}")
        return modules
    except Exception as e:
        print(f"❌ Error in list_modules: {e}")
        import traceback
        traceback.print_exc()
        raise

@router.post("/", response_model=ModuleResponse, dependencies=[Depends(require_admin)])
async def create_module(
    module: ModuleCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new module
    
    Admin only endpoint
    """
    # Check if module already exists
    existing = db.query(Module).filter(Module.code == module.code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Module already exists")
    
    new_module = Module(
        code=module.code,
        name=module.name,
        credits=module.credits
    )
    db.add(new_module)
    db.commit()
    db.refresh(new_module)
    
    return new_module

@router.put("/{module_id}", response_model=ModuleResponse, dependencies=[Depends(require_admin)])
async def update_module(
    module_id: int,
    module: ModuleCreate,
    db: Session = Depends(get_db)
):
    """
    Update module details
    
    Admin only endpoint
    """
    existing = db.query(Module).filter(Module.id == module_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail="Module not found")
    
    existing.code = module.code
    existing.name = module.name
    existing.credits = module.credits
    
    db.commit()
    db.refresh(existing)
    
    return existing

@router.get("/{module_id}/results", response_model=ModuleWithResults)
async def get_module_results(
    module_id: int,
    sort_by: str = "index",  # name, index, grade
    order: str = "asc",  # asc, desc
    db: Session = Depends(get_db)
):
    """
    Get module with all student results
    
    Supports sorting by: name, index, grade
    """
    # Fetch module
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")
    
    # Fetch all results for this module with student details
    results = db.query(Result, Student).join(
        Student, Result.student_id == Student.id
    ).filter(
        Result.module_id == module_id,
        Student.is_enrolled == True
    ).all()
    
    # Build result items
    result_items = []
    for result, student in results:
        result_items.append(StudentResultItem(
            index_number=student.index_number,
            initials=student.initials,
            full_name=student.full_name,
            grade=result.grade,
            semester=result.semester
        ))
    
    # Sort results
    if sort_by == "name":
        result_items.sort(
            key=lambda x: (x.full_name or x.initials or x.index_number).lower(),
            reverse=(order == "desc")
        )
    elif sort_by == "grade":
        # Grade order: A+, A, A-, B+, B, B-, C+, C, C-, D+, D, E, AB
        grade_order = {"A+": 0, "A": 1, "A-": 2, "B+": 3, "B": 4, "B-": 5,
                      "C+": 6, "C": 7, "C-": 8, "D+": 9, "D": 10, "E": 11, "AB": 12}
        result_items.sort(
            key=lambda x: grade_order.get(x.grade, 99),
            reverse=(order == "desc")
        )
    else:  # index
        result_items.sort(
            key=lambda x: x.index_number,
            reverse=(order == "desc")
        )
    
    return ModuleWithResults(
        id=module.id,
        code=module.code,
        name=module.name,
        credits=module.credits,
        total_students=len(result_items),
        results=result_items
    )

@router.delete("/{module_id}", dependencies=[Depends(require_admin)])
async def delete_module(
    module_id: int,
    force: bool = False,  # Optional query param to force delete with results
    db: Session = Depends(get_db)
):
    """
    Delete a module
    
    Admin only endpoint
    
    If module has results, you must pass force=true to delete it along with all results
    """
    module = db.query(Module).filter(Module.id == module_id).first()
    if not module:
        raise HTTPException(status_code=404, detail="Module not found")
    
    # Check if module has results
    result_count = db.query(Result).filter(Result.module_id == module_id).count()
    
    if result_count > 0 and not force:
        raise HTTPException(
            status_code=400, 
            detail=f"Cannot delete module with {result_count} student results. Use force=true to delete anyway."
        )
    
    # Delete all results first if force is true
    if result_count > 0 and force:
        db.query(Result).filter(Result.module_id == module_id).delete()
    
    # Delete the module
    db.delete(module)
    db.commit()
    
    return {"message": "Module deleted successfully", "deleted_results": result_count if force else 0}

