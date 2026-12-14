from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import shutil
import os
import sqlite3
from backend.database import init_db, get_db

app = FastAPI(title="LAASKEN")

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
    # Automatically create default admin account if table is empty
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            ("admin", "admin123", "admin"),
        )
        conn.commit()
    conn.close()


class UserCreate(BaseModel):
    username: str
    password: str
    role: str


class UserLogin(BaseModel):
    username: str
    password: str


class PasswordUpdate(BaseModel):
    new_password: str


class PatientCreate(BaseModel):
    full_name: str
    age: int
    gender: str
    phone: str
    allergies: str


class ConsultationCreate(BaseModel):
    patient_id: int
    doctor_username: str
    weight: str
    height: str
    temperature: str
    blood_pressure: str
    clinical_notes: str


class InventoryCreate(BaseModel):
    medicine_name: str
    stock_quantity: int
    unit_price: float


class DispenseStock(BaseModel):
    medicine_name: str
    quantity_sold: int


class LabOrderCreate(BaseModel):
    patient_id: int
    test_type: str


class PrescriptionCreate(BaseModel):
    patient_id: int
    medicine: str
    dosage: str


# --- AUTHENTICATION & USER MANAGEMENT ---
@app.post("/api/login")
def login(credentials: UserLogin):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM users WHERE username = ? AND password = ?",
        (credentials.username, credentials.password),
    )
    user = cursor.fetchone()
    conn.close()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid username or password.")
    return {
        "message": "Login successful",
        "role": user["role"],
        "username": user["username"],
    }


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
            raise HTTPException(
                status_code=400, detail="Chemist limit reached! Maximum 2 allowed."
            )

    try:
        cursor.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
            (user.username, user.password, user.role),
        )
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
    cursor.execute("SELECT id, username, role FROM users")
    users = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return users


@app.put("/api/users/{user_id}/password")
def update_password(user_id: int, data: PasswordUpdate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "UPDATE users SET password = ? WHERE id = ?", (data.new_password, user_id)
    )
    conn.commit()
    conn.close()
    return {"message": "Password updated successfully"}


@app.delete("/api/users/{user_id}")
def delete_user(user_id: int):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    return {"message": "User deleted successfully"}


# --- PATIENTS ---
@app.post("/api/patients")
def register_patient(patient: PatientCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO patients (full_name, age, gender, phone, allergies) VALUES (?, ?, ?, ?, ?)",
        (
            patient.full_name,
            patient.age,
            patient.gender,
            patient.phone,
            patient.allergies,
        ),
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


# --- DOCTOR CONSULTATION ---
@app.post("/api/consultations")
def save_consultation(record: ConsultationCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO consultation_records (patient_id, doctor_username, weight, height, temperature, blood_pressure, clinical_notes)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            record.patient_id,
            record.doctor_username,
            record.weight,
            record.height,
            record.temperature,
            record.blood_pressure,
            record.clinical_notes,
        ),
    )
    conn.commit()
    conn.close()
    return {"message": "Consultation record saved successfully"}


@app.get("/api/consultations")
def get_consultations():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT c.*, p.full_name FROM consultation_records c JOIN patients p ON c.patient_id = p.id"
    )
    records = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return records


# --- CHEMIST INVENTORY & DISPENSING ---
@app.post("/api/inventory")
def add_inventory(item: InventoryCreate):
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO medicine_inventory (medicine_name, stock_quantity, unit_price) VALUES (?, ?, ?)",
            (item.medicine_name, item.stock_quantity, item.unit_price),
        )
        conn.commit()
        conn.close()
        return {"message": "Medicine added to inventory"}
    except sqlite3.IntegrityError:
        conn.close()
        raise HTTPException(
            status_code=400, detail="Medicine already exists in inventory."
        )


@app.get("/api/inventory")
def get_inventory():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM medicine_inventory")
    items = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return items


@app.post("/api/inventory/dispense")
def dispense_medicine(data: DispenseStock):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT stock_quantity FROM medicine_inventory WHERE medicine_name = ?",
        (data.medicine_name,),
    )
    item = cursor.fetchone()

    if not item:
        conn.close()
        raise HTTPException(
            status_code=404, detail="Medicine not found in inventory store."
        )

    current_stock = item["stock_quantity"]
    if current_stock < data.quantity_sold:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Insufficient stock! Only {current_stock} units available.",
        )

    new_stock = current_stock - data.quantity_sold
    cursor.execute(
        "UPDATE medicine_inventory SET stock_quantity = ? WHERE medicine_name = ?",
        (new_stock, data.medicine_name),
    )
    conn.commit()
    conn.close()
    return {"message": "Stock updated successfully", "remaining_stock": new_stock}


# --- LAB & X-RAY ---
@app.post("/api/lab-orders")
def create_lab_order(order: LabOrderCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO lab_orders (patient_id, test_type) VALUES (?, ?)",
        (order.patient_id, order.test_type),
    )
    conn.commit()
    conn.close()
    return {"message": "Lab test ordered"}


@app.get("/api/lab-orders")
def get_lab_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT l.*, p.full_name FROM lab_orders l JOIN patients p ON l.patient_id = p.id"
    )
    orders = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return orders


@app.post("/api/xray-orders")
async def create_xray_order(
    patient_id: int = Form(...),
    body_part: str = Form(...),
    file: UploadFile = File(...),
):
    file_path = os.path.join(UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO xray_orders (patient_id, body_part, image_path) VALUES (?, ?, ?)",
        (patient_id, body_part, file_path),
    )
    conn.commit()
    conn.close()
    return {"message": "X-ray image uploaded and ordered"}


@app.get("/api/xray-orders")
def get_xray_orders():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT x.*, p.full_name FROM xray_orders x JOIN patients p ON x.patient_id = p.id"
    )
    orders = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return orders


# --- CHEMIST PRESCRIPTIONS ---
@app.post("/api/prescriptions")
def create_prescription(presc: PrescriptionCreate):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO prescriptions (patient_id, medicine, dosage) VALUES (?, ?, ?)",
        (presc.patient_id, presc.medicine, presc.dosage),
    )
    conn.commit()
    conn.close()
    return {"message": "Prescription sent to chemist"}


@app.get("/api/prescriptions")
def get_prescriptions():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT pr.*, p.full_name FROM prescriptions pr JOIN patients p ON pr.patient_id = p.id"
    )
    prescriptions = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return prescriptions


# Mount the frontend folder so FastAPI serves index.html at root "/"
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")