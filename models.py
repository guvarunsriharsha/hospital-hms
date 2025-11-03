from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(140), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role = db.Column(db.String(20), nullable=False)  # 'admin','doctor','patient'
    phone = db.Column(db.String(30))
    specialization = db.Column(db.String(120))  # for doctors
    availability = db.Column(db.Text)  # JSON list of "YYYY-MM-DD|HH:MM" strings
    blacklisted = db.Column(db.Boolean, default=False)

    def set_availability(self, slots):
        # slots: list of "YYYY-MM-DD|HH:MM"
        self.availability = json.dumps(slots)

    def get_availability(self):
        if not self.availability:
            return []
        try:
            return json.loads(self.availability)
        except:
            return []

class Appointment(db.Model):
    __tablename__ = 'appointments'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    date = db.Column(db.String(20), nullable=False)  # YYYY-MM-DD
    time = db.Column(db.String(10), nullable=False)  # HH:MM
    status = db.Column(db.String(20), default='Booked')  # Booked/Completed/Cancelled
    diagnosis = db.Column(db.Text)
    prescription = db.Column(db.Text)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    patient = db.relationship('User', foreign_keys=[patient_id], backref='patient_appointments')
    doctor = db.relationship('User', foreign_keys=[doctor_id], backref='doctor_appointments')
