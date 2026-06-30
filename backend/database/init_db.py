"""
Database initialization script
Run this to create/reset the database schema
"""
import os
import sys
from pathlib import Path

# Add parent directory to path
sys.path.append(str(Path(__file__).parent.parent))

from database.connection import engine, Base, test_connection
from models.database_models import User, Module, Student, Result

def init_db():
    """Initialize database tables"""
    print("🔄 Initializing database...")
    
    # Test connection first
    if not test_connection():
        print("❌ Cannot connect to database. Check your DATABASE_URL in .env")
        return False
    
    try:
        # Create all tables
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
        return True
    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        return False

def reset_db():
    """Drop and recreate all tables (WARNING: deletes all data!)"""
    print("⚠️  WARNING: This will delete ALL data!")
    confirm = input("Type 'yes' to continue: ")
    
    if confirm.lower() != 'yes':
        print("❌ Cancelled")
        return
    
    print("🔄 Dropping all tables...")
    Base.metadata.drop_all(bind=engine)
    print("✅ Tables dropped")
    
    init_db()

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Database management")
    parser.add_argument("--reset", action="store_true", help="Reset database (delete all data)")
    args = parser.parse_args()
    
    if args.reset:
        reset_db()
    else:
        init_db()
