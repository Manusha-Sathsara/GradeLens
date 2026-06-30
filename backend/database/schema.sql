-- GradeLens Database Schema
-- PostgreSQL 15+

-- Users table with role-based access
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) CHECK (role IN ('admin', 'student')) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Modules table
CREATE TABLE IF NOT EXISTS modules (
    id SERIAL PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    name VARCHAR(255) NOT NULL,
    credits DECIMAL(3,1) NOT NULL CHECK (credits > 0),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Students table with enrollment tracking
CREATE TABLE IF NOT EXISTS students (
    id SERIAL PRIMARY KEY,
    index_number VARCHAR(20) UNIQUE NOT NULL,
    initials VARCHAR(100),
    full_name VARCHAR(255),
    batch_year INTEGER NOT NULL,
    is_enrolled BOOLEAN DEFAULT FALSE,
    user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Results table with upsert constraint
CREATE TABLE IF NOT EXISTS results (
    id SERIAL PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    module_id INTEGER NOT NULL REFERENCES modules(id) ON DELETE CASCADE,
    grade VARCHAR(5) NOT NULL,
    semester INTEGER NOT NULL CHECK (semester > 0),
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Composite unique constraint for upsert logic (handles repeats)
    CONSTRAINT unique_student_module UNIQUE (student_id, module_id)
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_results_student ON results(student_id);
CREATE INDEX IF NOT EXISTS idx_results_module ON results(module_id);
CREATE INDEX IF NOT EXISTS idx_students_index ON students(index_number);
CREATE INDEX IF NOT EXISTS idx_modules_code ON modules(code);
CREATE INDEX IF NOT EXISTS idx_students_enrolled ON students(is_enrolled);

-- Insert default admin user (password: admin123)
-- Password hash generated with bcrypt
INSERT INTO users (username, password_hash, role) 
VALUES ('admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/LewY5GyYqVr/qvXqO', 'admin')
ON CONFLICT (username) DO NOTHING;

-- Sample modules for testing (optional - can be removed)
INSERT INTO modules (code, name, credits) VALUES
    ('IS2104', 'Database Systems', 3.0),
    ('IS2105', 'Software Engineering', 3.0),
    ('IS2106', 'Data Structures', 4.0)
ON CONFLICT (code) DO NOTHING;
