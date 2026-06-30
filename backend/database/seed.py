"""
Seed database with default data
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from database.connection import SessionLocal
from models.database_models import User, Module
from services.auth import get_password_hash

def seed_data():
    """Add default admin user and sample modules"""
    db = SessionLocal()
    
    try:
        # Check if admin exists
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            print("Creating default admin user...")
            admin = User(
                username="admin",
                password_hash=get_password_hash("admin123"),
                role="admin"
            )
            db.add(admin)
            print("✅ Admin user created")
        else:
            print("ℹ️  Admin user already exists")
        
        # Check if modules exist
        module_count = db.query(Module).count()
        if module_count == 0:
            print("Creating sample modules...")
            modules = [
                Module(code="IS2104", name="Database Systems", credits=3.0),
                Module(code="IS2105", name="Software Engineering", credits=3.0),
                Module(code="IS2106", name="Web Development", credits=3.0),
            ]
            for m in modules:
                db.add(m)
            print(f"✅ Created {len(modules)} sample modules")
        else:
            print(f"ℹ️  {module_count} modules already exist")
        
        db.commit()
        print("\n✅ Database seeded successfully!")
        
    except Exception as e:
        print(f"❌ Error seeding database: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    seed_data()
