# Hospital Management System (Flask + SQLite)

## Run locally
1. Create and activate virtualenv.
2. `pip install -r requirements.txt`
3. `python app.py`
4. Go to http://127.0.0.1:5000

## Pre-seeded admin
- email: admin@hospital.com
- password: adminpass

## Features
- Roles: Admin, Doctor, Patient
- Admin can manage doctors & patients and view/search appointments
- Doctors set availability, view assigned appointments, mark Completed/Cancelled, add diagnosis/prescription
- Patients register/login, view doctors, book/cancel/reschedule appointments, view history
- Data stored in SQLite, created programmatically
