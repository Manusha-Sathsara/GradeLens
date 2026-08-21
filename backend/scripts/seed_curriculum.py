"""Idempotent curriculum seeder for SUSL FOC (Handbook 2022/2023 — 139 credits)."""
from pathlib import Path
import sys
from typing import Dict, List, Tuple

from sqlalchemy import select
from sqlalchemy.orm import Session

# Allow running directly via `python scripts/seed_curriculum.py`
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from database.connection import SessionLocal, create_all_tables  # noqa: E402
from models.database_models import DegreeProgram, Department, Module  # noqa: E402

# Tuple format: (code, name, credits, semester, category, is_gpa)
CURRICULUM_MODULES: List[Tuple[str, str, float, int, str, bool]] = [
    # Semester I (16 compulsory GPA + 5 non-GPA = 21 credits)
    ("IS1101", "Fundamentals of Information Systems", 2.0, 1, "compulsory", True),
    ("IS1102", "Structured Programming Techniques", 2.0, 1, "compulsory", True),
    ("IS1103", "Structured Programming Practicum", 1.0, 1, "compulsory", True),
    ("IS1104", "Theories of Information Systems", 2.0, 1, "compulsory", True),
    ("IS1105", "Computer System Organization", 2.0, 1, "compulsory", True),
    ("IS1106", "Foundations of Web Technologies", 2.0, 1, "compulsory", True),
    ("IS1107", "Personal Productivity with Information Technology", 1.0, 1, "compulsory", True),
    ("IS1108", "Fundamentals of Mathematics", 2.0, 1, "compulsory", True),
    ("IS1109", "Statistics & Probability Theory", 2.0, 1, "compulsory", True),
    ("IS1110", "Communication Skills I", 2.0, 1, "non_gpa", False),
    ("IS1111", "Academic Integrity", 1.0, 1, "non_gpa", False),
    ("IS-EGP-1101", "General English I", 2.0, 1, "non_gpa", False),
    # Semester II (16 compulsory GPA + 4 non-GPA = 20 credits)
    ("IS2101", "Object Oriented Programming", 2.0, 2, "compulsory", True),
    ("IS2102", "Object Oriented Programming Practicum", 1.0, 2, "compulsory", True),
    ("IS2103", "Emerging IS Technologies", 1.0, 2, "compulsory", True),
    ("IS2104", "Database Systems", 2.0, 2, "compulsory", True),
    ("IS2105", "Database Management Systems Practicum", 1.0, 2, "compulsory", True),
    ("IS2106", "System Analysis & Design", 1.0, 2, "compulsory", True),
    ("IS2107", "Social & Professional Issues", 1.0, 2, "compulsory", True),
    ("IS2108", "Human Computer Interaction", 2.0, 2, "compulsory", True),
    ("IS2109", "Information Assurance & Security", 2.0, 2, "compulsory", True),
    ("IS2110", "Software Project Initiation & Planning", 1.0, 2, "compulsory", True),
    ("IS2111", "Advanced Mathematics", 2.0, 2, "compulsory", True),
    ("IS2112", "Communication Skills II", 2.0, 2, "non_gpa", False),
    ("IS-EGP-1201", "General English II", 2.0, 2, "non_gpa", False),
    # Semester III (16 compulsory GPA + 2 non-GPA = 18 credits)
    ("IS3101", "Object Oriented Analysis & Design", 2.0, 3, "compulsory", True),
    ("IS3102", "Data Structures & Algorithms", 2.0, 3, "compulsory", True),
    ("IS3103", "IT Governance", 2.0, 3, "compulsory", True),
    ("IS3104", "Software Engineering", 2.0, 3, "compulsory", True),
    ("IS3105", "IS Risk Management", 2.0, 3, "compulsory", True),
    ("IS3106", "IS Sustainability", 1.0, 3, "compulsory", True),
    ("IS3107", "Management Information Systems", 2.0, 3, "compulsory", True),
    ("IS3108", "E-Business", 1.0, 3, "compulsory", True),
    ("IS3109", "Digital Innovation", 2.0, 3, "compulsory", True),
    ("IS-EAP-2101", "Academic English I", 2.0, 3, "non_gpa", False),
    # Semester IV (17 compulsory GPA + 2 non-GPA = 19 credits)
    ("IS4101", "IT Auditing", 2.0, 4, "compulsory", True),
    ("IS4102", "Web Application Development", 2.0, 4, "compulsory", True),
    ("IS4103", "Operating Systems", 2.0, 4, "compulsory", True),
    ("IS4104", "System Administration and Maintenance", 2.0, 4, "compulsory", True),
    ("IS4105", "IT Procurement Management", 1.0, 4, "compulsory", True),
    ("IS4106", "Software Architecture", 2.0, 4, "compulsory", True),
    ("IS4107", "Professionalism & Ethics in Computing", 1.0, 4, "compulsory", True),
    ("IS4108", "IS Strategies", 1.0, 4, "compulsory", True),
    ("IS4109", "Agile Software Development", 2.0, 4, "compulsory", True),
    ("IS4110", "Capstone Project", 2.0, 4, "compulsory", True),
    ("IS-EAP-2201", "Academic English II", 2.0, 4, "non_gpa", False),
    # Semester V (12 compulsory GPA + 2 non-GPA + 6 elective required from 10 = 20 credits)
    ("IS5101", "Entrepreneurship & Innovation", 1.0, 5, "compulsory", True),
    ("IS5102", "Enterprise Architecture", 1.0, 5, "compulsory", True),
    ("IS5103", "High Performance Computing", 2.0, 5, "compulsory", True),
    ("IS5104", "Software Process Management", 1.0, 5, "compulsory", True),
    ("IS5105", "Business Process Management", 2.0, 5, "compulsory", True),
    ("IS5106", "UI/UX Practicum", 1.0, 5, "compulsory", True),
    ("IS5107", "Project Management Practicum", 1.0, 5, "compulsory", True),
    ("IS5108", "Business Intelligence", 2.0, 5, "compulsory", True),
    ("IS5109", "IS Project for Community", 1.0, 5, "compulsory", True),
    ("IS-EBP-3101", "Business English", 2.0, 5, "non_gpa", False),
    ("IS5110", "Advanced Database Systems", 2.0, 5, "elective", True),
    ("IS5111", "Data Communication & Networks", 2.0, 5, "elective", True),
    ("IS5112", "Design Patterns & Anti-patterns", 2.0, 5, "elective", True),
    ("IS5113", "Software Quality Assurance", 2.0, 5, "elective", True),
    ("IS5114", "Data Mining & Analytics", 2.0, 5, "elective", True),
    # Semester VI (6 compulsory Industrial Training = 6 credits)
    ("IS6101", "Industrial Training", 6.0, 6, "industrial_training", True),
    # Semester VII (10 compulsory GPA + 4 elective required from 9 = 14 credits)
    ("IS7101", "Research Methodologies", 2.0, 7, "compulsory", True),
    ("IS7102", "IT Law", 1.0, 7, "compulsory", True),
    ("IS7103", "Business Process Simulation", 2.0, 7, "compulsory", True),
    ("IS7104", "Enterprise Modelling Ontologies", 2.0, 7, "compulsory", True),
    ("IS7105", "Organizational Behavior & Management", 1.0, 7, "compulsory", True),
    ("IS7106", "Cloud Computing", 2.0, 7, "compulsory", True),
    ("IS7107", "Mobile Application Development", 1.0, 7, "elective", True),
    ("IS7108", "Web Service Technologies", 2.0, 7, "elective", True),
    ("IS7109", "Geographical Information Systems", 2.0, 7, "elective", True),
    ("IS7110", "Statistical Distribution & Inferences", 1.0, 7, "elective", True),
    ("IS7111", "Advanced Programming Practicum", 1.0, 7, "elective", True),
    ("IS7112", "Machine Learning", 2.0, 7, "elective", True),
    # Semester VIII (17 compulsory GPA incl. 8 cr Research Project + 4 elective from 9 = 21 credits)
    ("IS8101", "Research Project in IS", 8.0, 8, "research_project", True),
    ("IS8102", "Business/IT Alignment", 2.0, 8, "compulsory", True),
    ("IS8103", "Human Resource Management", 2.0, 8, "compulsory", True),
    ("IS8104", "Scientific Communication", 1.0, 8, "compulsory", True),
    ("IS8105", "IS Economics", 2.0, 8, "compulsory", True),
    ("IS8106", "Computer System Security", 2.0, 8, "compulsory", True),
    ("IS8107", "Supply Chain Management", 2.0, 8, "elective", True),
    ("IS8108", "Advanced Computer Networks", 2.0, 8, "elective", True),
    ("IS8109", "Process Mining", 2.0, 8, "elective", True),
    ("IS8110", "Digital Business Model", 1.0, 8, "elective", True),
    ("IS8111", "Game Development", 2.0, 8, "elective", True),
]


def seed_curriculum(db: Session) -> Dict[str, int]:
    """Idempotently seed DCIS department, IS/CIS degree programs, and 85 official modules."""
    dept = db.scalar(select(Department).where(Department.code == "DCIS"))
    if dept is None:
        dept = Department(
            code="DCIS",
            name="Department of Computing & Information Systems",
            faculty="Faculty of Computing",
        )
        db.add(dept)
        db.flush()

    programs_spec = [
        (
            "BScHons_IS",
            "Bachelor of Science Honours in Information Systems",
            "BScHons (Inf Sys)",
        ),
        (
            "BScHons_CIS",
            "Bachelor of Science Honours in Computing and Information Systems",
            "BScHons (Comp Inf Sys)",
        ),
    ]
    program_map: Dict[str, DegreeProgram] = {}
    for code, name, short_name in programs_spec:
        prog = db.scalar(select(DegreeProgram).where(DegreeProgram.code == code))
        if prog is None:
            prog = DegreeProgram(
                department_id=dept.id,
                code=code,
                name=name,
                short_name=short_name,
                total_credits_required=139.0,
                gpa_credits_required=124.0,
                non_gpa_credits_required=15.0,
            )
            db.add(prog)
            db.flush()
        program_map[code] = prog

    is_program = program_map["BScHons_IS"]
    created = 0
    updated = 0

    for code, name, credits, semester, category, is_gpa in CURRICULUM_MODULES:
        existing = db.scalar(select(Module).where(Module.code == code))
        if existing is None:
            db.add(
                Module(
                    code=code,
                    name=name,
                    credits=credits,
                    semester=semester,
                    category=category,
                    is_gpa=is_gpa,
                    degree_program_id=is_program.id,
                )
            )
            created += 1
        else:
            existing.name = name
            existing.credits = credits
            existing.semester = semester
            existing.category = category
            existing.is_gpa = is_gpa
            if existing.degree_program_id is None:
                existing.degree_program_id = is_program.id
            updated += 1

    db.commit()
    return {
        "departments": 1,
        "degree_programs": len(program_map),
        "modules_created": created,
        "modules_updated": updated,
        "total_catalog_modules": len(CURRICULUM_MODULES),
    }


def main() -> None:
    create_all_tables()
    with SessionLocal() as db:
        stats = seed_curriculum(db)
        print(f"Curriculum seed complete: {stats}")


if __name__ == "__main__":
    main()
