from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import shutil
import os
import sqlite3
from database import init_db, get_db

app = FastAPI()

# Enable CORS so the JavaScript frontend can talk to Python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@app.on_event("startup")
def startup_event():
    init_db()

class UserCreate(BaseModel):
    username: str
    role: str # 'chemist', 'consultation_doctor', 'lab_tech', 'xray_tech', 'receptionist'

class PatientCreate(BaseModel):
    full_name: str
    age: int
    gender: str
    phone: str
    allergies: str

class LabOrderCreate(BaseModel):
    patient_id: int
    test_type: str

class PrescriptionCreate(BaseModel):
    patient_id: int
    medicine: str
    dosage: str

# --- USER MANAGEMENT & LIMIT ENFORCEMENT ---
@app.post("/api/users")
def create_user(user: UserCreate):
    conn = get_db()
    cursor = conn.cursor()

    # Enforce Chemist Limit (Max 2)
    if user.role == "chemist":
        cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'chemist'")
        count = cursor.fetchone()[0]
        if count >= 2:
            conn.close()
            raise HTTPException(status_code=400, detail="Chemist limit reached! Maximum 2 allowed.")

    try:
        cursor.execute("INSERT INTO users (username, role) VALUES (?, ?)", (user.username, user.role))
        conn.commit()
        conn.close()
        return {"message": "User registered successfully"}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already exists.")

@app.get("/api/users")
def get_users():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users")
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return users

# --- RECEPTION: PATIENT REGISTRATION ---
@app.post("/api/patients")
def register_patient(patient: PatientCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO patients (full_name, age, gender, phone, allergies) VALUES (?, ?, ?, ?, ?)",
        (patient.full_name, patient.age, patient.gender, patient.phone, patient.allergies)
    )
    conn.commit()
    patient_id = cursor.lastrowid
    conn.close()
    return {"message": "Patient registered", "patient_id": patient_id}

@app.get("/api/patients")
def get_patients():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM patients")
    patients = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return patients

# --- DOCTOR HUB: LAB ORDERS ---
@app.post("/api/lab-orders")
def create_lab_order(order: LabOrderCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO lab_orders (patient_id, test_type) VALUES (?, ?)", (order.patient_id, order.test_type))
    conn.commit()
    conn.close()
    return {"message": "Lab test ordered"}

@app.get("/api/lab-orders")
def get_lab_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT l.*, p.full_name FROM lab_orders l JOIN patients p ON l.patient_id = p.id")
    orders = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return orders

# --- DOCTOR HUB: X-RAY ORDERS & FILE UPLOAD ---
@app.post("/api/xray-orders")
async def create_xray_order(patient_id: int = Form(...), body_part: str = Form(...), file: UploadFile = File(...)):
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO xray_orders (patient_id, body_part, image_path) VALUES (?, ?, ?)", (patient_id, body_part, file_path))
    conn.commit()
    conn.close()
    return {"message": "X-ray image uploaded and ordered"}

@app.get("/api/xray-orders")
def get_xray_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT x.*, p.full_name FROM xray_orders x JOIN patients p ON x.patient_id = p.id")
    orders = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return orders

# --- CHEMIST: PRESCRIPTIONS ---
@app.post("/api/prescriptions")
def create_prescription(presc: PrescriptionCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO prescriptions (patient_id, medicine, dosage) VALUES (?, ?, ?)", (presc.patient_id, presc.medicine, presc.dosage))
    conn.commit()
    conn.close()
    return {"message": "Prescription sent to chemist"}

@app.get("/api/prescriptions")
def get_prescriptions():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT pr.*, p.full_name FROM prescriptions pr JOIN patients p ON pr.patient_id = p.id")
    prescriptions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return prescriptions