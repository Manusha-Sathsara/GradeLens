"""
Pydantic models for request/response validation
"""
from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime

# ============= User Models =============

class UserBase(BaseModel):
    username: str
    role: str = Field(..., pattern="^(admin|student)$")

class UserCreate(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str

# ============= Module Models =============

class ModuleBase(BaseModel):
    code: str = Field(..., max_length=20)
    name: str
    credits: float = Field(..., gt=0)

class ModuleCreate(ModuleBase):
    pass

class ModuleResponse(ModuleBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# ============= Student Models =============

class StudentBase(BaseModel):
    index_number: str = Field(..., max_length=20)
    initials: Optional[str] = None
    full_name: Optional[str] = None
    batch_year: int

class StudentCreate(StudentBase):
    is_enrolled: bool = True

class StudentResponse(StudentBase):
    id: int
    is_enrolled: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

# ============= Result Models =============

class ResultBase(BaseModel):
    grade: str = Field(..., max_length=5)
    semester: int = Field(..., gt=0)

class ResultCreate(ResultBase):
    student_id: int
    module_id: int

class ResultResponse(ResultBase):
    id: int
    student_id: int
    module_id: int
    uploaded_at: datetime
    
    class Config:
        from_attributes = True

class ResultWithDetails(ResultResponse):
    student_index: str
    student_name: Optional[str]
    module_code: str
    module_name: str

# ============= OCR Models =============

class OCRResultItem(BaseModel):
    index: str
    grade: str

class OCRResponse(BaseModel):
    module: str
    semester: int
    results: List[OCRResultItem]

class EnrollmentItem(BaseModel):
    index: str
    initials: str
    name: str

# ============= Upload Response Models =============

class UploadWarning(BaseModel):
    index: str
    grade: Optional[str] = None
    reason: str

class UploadResultsResponse(BaseModel):
    success: bool
    module: str
    saved: int
    skipped: int
    warnings: List[UploadWarning]
    new_module: bool = False

class EnrollmentUploadResponse(BaseModel):
    success: bool
    enrolled_count: int
    duplicates: int
    students: List[StudentResponse]

# ============= GPA Models =============

class SGPAItem(BaseModel):
    semester: int
    sgpa: float
    credits: float

class GPAResponse(BaseModel):
    index_number: str
    full_name: Optional[str]
    cgpa: float
    total_credits: float
    sgpa_by_semester: List[SGPAItem]

class LeaderboardItem(BaseModel):
    rank: int
    index_number: str
    cgpa: float
    total_credits: float

class LeaderboardResponse(BaseModel):
    leaderboard: List[LeaderboardItem]
    total_students: int

# ============= Module Management Models =============

class StudentResultItem(BaseModel):
    """Student result for a specific module"""
    index_number: str
    initials: Optional[str]
    full_name: Optional[str]
    grade: str
    semester: int
    
class ModuleWithResults(BaseModel):
    """Module with all student results"""
    id: int
    code: str
    name: str
    credits: float
    total_students: int
    results: List[StudentResultItem]
    
    class Config:
        from_attributes = True

# ============= Student Management Models =============

class StudentListItem(BaseModel):
    """Student summary for listing"""
    id: int
    index_number: str
    initials: Optional[str]
    full_name: Optional[str]
    batch_year: int
    cgpa: float
    total_credits: float
    
class StudentResultDetail(BaseModel):
    """Individual result with module details"""
    module_code: str
    module_name: str
    credits: float
    grade: str
    semester: int
    grade_point: float
    
class StudentWithResults(BaseModel):
    """Student with all results and GPA"""
    index_number: str
    initials: Optional[str]
    full_name: Optional[str]
    batch_year: int
    cgpa: float
    total_credits: float
    results: List[StudentResultDetail]
    sgpa_by_semester: List[SGPAItem]
