"""
Enrollment Parser Service
Handles CSV/Excel/Image enrollment list uploads
"""
import pandas as pd
import os
from typing import List, Dict
from services.vision_parser import parse_enrollment_list

def parse_csv_enrollment(file_path: str) -> List[Dict]:
    """
    Parse CSV enrollment file
    
    Args:
        file_path: Path to CSV file
        
    Returns:
        List of students with index, initials, and name
    """
    try:
        # Read CSV
        df = pd.read_csv(file_path)
        
        # Expected columns (flexible matching)
        index_col = None
        initials_col = None
        name_col = None
        
        for col in df.columns:
            col_lower = col.lower().strip()
            if 'index' in col_lower or 'number' in col_lower:
                index_col = col
            elif 'initial' in col_lower:
                initials_col = col
            elif 'name' in col_lower or 'full' in col_lower:
                name_col = col
        
        if not index_col:
            raise ValueError("Could not find index number column in CSV")
        
        # Extract data
        students = []
        for _, row in df.iterrows():
            student = {
                "index": str(row[index_col]).strip(),
                "initials": str(row[initials_col]).strip() if initials_col and pd.notna(row[initials_col]) else "",
                "name": str(row[name_col]).strip() if name_col and pd.notna(row[name_col]) else ""
            }
            students.append(student)
        
        return students
        
    except Exception as e:
        raise ValueError(f"Failed to parse CSV file: {e}")

def parse_excel_enrollment(file_path: str) -> List[Dict]:
    """
    Parse Excel enrollment file
    
    Args:
        file_path: Path to Excel file
        
    Returns:
        List of students with index, initials, and name
    """
    try:
        # Read Excel (first sheet)
        df = pd.read_excel(file_path, sheet_name=0)
        
        # Expected columns (flexible matching)
        index_col = None
        initials_col = None
        name_col = None
        
        for col in df.columns:
            col_lower = str(col).lower().strip()
            if 'index' in col_lower or 'number' in col_lower:
                index_col = col
            elif 'initial' in col_lower:
                initials_col = col
            elif 'name' in col_lower or 'full' in col_lower:
                name_col = col
        
        if not index_col:
            raise ValueError("Could not find index number column in Excel")
        
        # Extract data
        students = []
        for _, row in df.iterrows():
            student = {
                "index": str(row[index_col]).strip(),
                "initials": str(row[initials_col]).strip() if initials_col and pd.notna(row[initials_col]) else "",
                "name": str(row[name_col]).strip() if name_col and pd.notna(row[name_col]) else ""
            }
            students.append(student)
        
        return students
        
    except Exception as e:
        raise ValueError(f"Failed to parse Excel file: {e}")

def parse_enrollment_file(file_path: str) -> List[Dict]:
    """
    Parse enrollment file (auto-detect format)
    
    Args:
        file_path: Path to enrollment file
        
    Returns:
        List of students with index, initials, and name
    """
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext == '.csv':
        return parse_csv_enrollment(file_path)
    elif ext in ['.xlsx', '.xls']:
        return parse_excel_enrollment(file_path)
    elif ext in ['.png', '.jpg', '.jpeg']:
        return parse_enrollment_list(file_path)
    else:
        raise ValueError(f"Unsupported file format: {ext}")

def extract_batch_year(index_number: str) -> int:
    """
    Extract batch year from index number
    
    Args:
        index_number: Student index number (e.g., "22CIS0240")
        
    Returns:
        Batch year (e.g., 2022)
    """
    try:
        # Extract first 2 digits
        year_prefix = index_number[:2]
        year = 2000 + int(year_prefix)
        return year
    except:
        # Default to current year if extraction fails
        from datetime import datetime
        return datetime.now().year
