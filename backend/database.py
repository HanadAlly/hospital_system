import sqlite3

DB_FILE = "hospital.db"

def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    # Users table with password support
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL
        )
    """)
    
    # Patients table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            age INTEGER,
            gender TEXT,
            phone TEXT,
            allergies TEXT
        )
    """)

    # Consultation Records table (Doctor examination details & vitals)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS consultation_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            doctor_username TEXT,
            weight TEXT,
            height TEXT,
            temperature TEXT,
            blood_pressure TEXT,
            clinical_notes TEXT,
            FOREIGN KEY(patient_id) REFERENCES patients(id)
        )
    """)

    # Medicine Inventory table for Chemist
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS medicine_inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            medicine_name TEXT UNIQUE NOT NULL,
            stock_quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL
        )
    """)

    # Lab orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS lab_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            test_type TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY(patient_id) REFERENCES patients(id)
        )
    """)

    # X-Ray orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS xray_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            body_part TEXT,
            image_path TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY(patient_id) REFERENCES patients(id)
        )
    """)

    # Prescriptions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prescriptions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id INTEGER,
            medicine TEXT,
            dosage TEXT,
            status TEXT DEFAULT 'Pending',
            FOREIGN KEY(patient_id) REFERENCES patients(id)
        )
    """)

    conn.commit()
    conn.close()