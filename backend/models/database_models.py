"""
SQLAlchemy ORM models
"""
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, CheckConstraint, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from database.connection import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'student')", name="check_role"),
    )

class Module(Base):
    __tablename__ = "modules"
    
    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    credits = Column(Float, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    results = relationship("Result", back_populates="module", cascade="all, delete-orphan")
    
    __table_args__ = (
        CheckConstraint("credits > 0", name="check_credits_positive"),
    )

class Student(Base):
    __tablename__ = "students"
    
    id = Column(Integer, primary_key=True, index=True)
    index_number = Column(String(20), unique=True, nullable=False, index=True)
    initials = Column(String(100))
    full_name = Column(String(255))
    batch_year = Column(Integer, nullable=False)
    is_enrolled = Column(Boolean, default=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"))
    created_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    results = relationship("Result", back_populates="student", cascade="all, delete-orphan")

class Result(Base):
    __tablename__ = "results"
    
    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True)
    module_id = Column(Integer, ForeignKey("modules.id", ondelete="CASCADE"), nullable=False, index=True)
    grade = Column(String(5), nullable=False)
    semester = Column(Integer, nullable=False)
    uploaded_at = Column(DateTime, server_default=func.now())
    
    # Relationships
    student = relationship("Student", back_populates="results")
    module = relationship("Module", back_populates="results")
    
    __table_args__ = (
        UniqueConstraint("student_id", "module_id", name="unique_student_module"),
        CheckConstraint("semester > 0", name="check_semester_positive"),
    )
