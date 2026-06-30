"""
Vision Parser Service using Google Gemini Flash
Extracts grades from scanned result sheets
"""
import os
import json
import google.generativeai as genai
from PIL import Image
from typing import Dict, List
from dotenv import load_dotenv

load_dotenv()

# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not found in environment variables")

genai.configure(api_key=GEMINI_API_KEY)

# Result sheet OCR prompt
RESULT_SHEET_PROMPT = """You are analyzing a university result sheet image.

TASK:
1. Extract the MODULE CODE from the header (e.g., "IS2104")
2. Extract the SEMESTER number (e.g., "2" from "Semester II")
3. Extract ALL index numbers and their corresponding grades from the table

RULES:
- Return ONLY valid JSON, no markdown or explanations
- Grades must be one of: A+, A, A-, B+, B, B-, C+, C, C-, D+, D, E, AB
- If a grade looks invalid or unclear, use "INVALID" as the grade value
- Extract ALL students from the grid, reading left to right, top to bottom

OUTPUT FORMAT (JSON only):
{
  "module": "IS2104",
  "semester": 2,
  "results": [
    {"index": "22FIS0447", "grade": "A-"},
    {"index": "22FIS0449", "grade": "B"},
    {"index": "22FIS0450", "grade": "AB"}
  ]
}
"""

# Enrollment list OCR prompt
ENROLLMENT_PROMPT = """You are analyzing a student enrollment list.

TASK:
Extract ALL rows with: Index Number, Initials, Full Name

RULES:
- Return ONLY valid JSON array, no markdown or explanations
- Each entry must have: index, initials, name
- Extract ALL students from the table

OUTPUT FORMAT (JSON only):
[
  {
    "index": "22CIS0240",
    "initials": "GALAHITIYAWA J.M.U.S.",
    "name": "JAYASUNDARA MUDIYANSELAGE USHAN SANUKA GALAHITIYAWA"
  },
  {
    "index": "22CIS0241",
    "initials": "BANDUPRIYA H.B.N.D.",
    "name": "HEWA BABARENDAGE NETHUM DULAWIN BANDUPRIYA"
  }
]
"""

def parse_result_sheet(image_path: str) -> Dict:
    """
    Parse result sheet using Gemini Flash Vision
    
    Args:
        image_path: Path to result sheet image
        
    Returns:
        Dictionary with module, semester, and results
    """
    try:
        # Validate file exists
        if not os.path.exists(image_path):
            raise ValueError(f"Image file not found: {image_path}")
        
        # Load and validate image
        try:
            img = Image.open(image_path)
            # Verify it's a valid image by trying to load it
            img.verify()
            # Reopen after verify (verify closes the file)
            img = Image.open(image_path)
        except Exception as e:
            raise ValueError(f"Invalid or corrupted image file: {str(e)}")
        
        # Use Gemini Flash model
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        # Generate content
        response = model.generate_content([RESULT_SHEET_PROMPT, img])
        
        # Extract JSON from response
        response_text = response.text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        
        response_text = response_text.strip()
        
        # Parse JSON
        data = json.loads(response_text)
        
        # Validate structure
        if not isinstance(data, dict):
            raise ValueError("Response is not a JSON object")
        
        if "module" not in data or "results" not in data:
            raise ValueError("Missing required fields: module or results")
        
        if not isinstance(data["results"], list):
            raise ValueError("Results must be a list")
        
        # Set default semester if not provided
        if "semester" not in data:
            data["semester"] = 1
        
        # Validate each result
        valid_grades = {"A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", 
                       "D+", "D", "E", "AB", "INVALID"}
        
        for result in data["results"]:
            if "index" not in result or "grade" not in result:
                raise ValueError("Each result must have index and grade")
            
            # Normalize grade
            result["grade"] = result["grade"].upper().strip()
            
            if result["grade"] not in valid_grades:
                result["grade"] = "INVALID"
        
        return data
        
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse JSON from OCR response: {e}")
    except Exception as e:
        raise ValueError(f"OCR processing failed: {str(e)}")

def parse_enrollment_list(image_path: str) -> List[Dict]:
    """
    Parse enrollment list using Gemini Flash Vision
    
    Args:
        image_path: Path to enrollment list image
        
    Returns:
        List of students with index, initials, and name
    """
    try:
        # Validate file exists
        if not os.path.exists(image_path):
            raise ValueError(f"Image file not found: {image_path}")
        
        # Load and validate image
        try:
            img = Image.open(image_path)
            # Verify it's a valid image by trying to load it
            img.verify()
            # Reopen after verify (verify closes the file)
            img = Image.open(image_path)
        except Exception as e:
            raise ValueError(f"Invalid or corrupted image file: {str(e)}")
        
        # Use Gemini Flash model
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        
        # Generate content
        response = model.generate_content([ENROLLMENT_PROMPT, img])
        
        # Extract JSON from response
        response_text = response.text.strip()
        
        # Remove markdown code blocks if present
        if response_text.startswith("```json"):
            response_text = response_text[7:]
        if response_text.startswith("```"):
            response_text = response_text[3:]
        if response_text.endswith("```"):
            response_text = response_text[:-3]
        
        response_text = response_text.strip()
        
        # Parse JSON
        data = json.loads(response_text)
        
        # Validate structure
        if not isinstance(data, list):
            raise ValueError("Response must be a JSON array")
        
        # Validate each entry
        for entry in data:
            if "index" not in entry:
                raise ValueError("Each entry must have an index field")
            # Initials and name are optional
            if "initials" not in entry:
                entry["initials"] = ""
            if "name" not in entry:
                entry["name"] = ""
        
        return data
        
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse JSON from OCR response: {e}")
    except Exception as e:
        raise ValueError(f"OCR processing failed: {str(e)}")

def test_gemini_connection():
    """Test Gemini API connection"""
    try:
        model = genai.GenerativeModel('models/gemini-2.5-flash')
        response = model.generate_content("Hello")
        return True
    except Exception as e:
        print(f"Gemini API test failed: {e}")
        return False
