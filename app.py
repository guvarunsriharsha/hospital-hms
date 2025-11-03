from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user, UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import os
import json

from models import db, User, Appointment

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, 'hms.db')

app = Flask(__name__, template_folder='templates')
app.config['SECRET_KEY'] = 'change-this-secret'
app.config['SQLALCHEMY_DATABASE_URI'] = f"sqlite:///{DB_PATH}"
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# Simple UserMixin wrapper for our User model
class LoginUser(UserMixin):
    def __init__(self, user):
        self.user = user
        self.id = user.id

    @property
    def is_active(self):
        return not self.user.blacklisted

def seed_admin():
    admin_email = "admin@hospital.com"
    admin = User.query.filter_by(email=admin_email).first()
    if not admin:
        pwd = generate_password_hash("adminpass")
        admin = User(name="Admin", email=admin_email, password_hash=pwd, role="admin")
        db.session.add(admin)
        db.session.commit()
        print("Seeded admin: admin@hospital.com / adminpass")

@login_manager.user_loader
def load_user(user_id):
    usr = User.query.get(int(user_id))
    if not usr:
        return None
    return LoginUser(usr)

@app.before_request
def create_tables():
    db.create_all()
    seed_admin()

@app.route('/')
def index():
    return render_template('index.html')

# ----------------- AUTH -----------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email').strip()
        pwd = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if not user:
            flash("Invalid credentials", "danger")
            return redirect(url_for('login'))
        if not check_password_hash(user.password_hash, pwd):
            flash("Invalid credentials", "danger")
            return redirect(url_for('login'))
        login_user(LoginUser(user))
        flash("Logged in", "success")
        if user.role == 'admin':
            return redirect(url_for('admin_dashboard'))
        elif user.role == 'doctor':
            return redirect(url_for('doctor_dashboard'))
        else:
            return redirect(url_for('patient_dashboard'))
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("Logged out", "info")
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    # Patient registration only
    if request.method == 'POST':
        name = request.form.get('name').strip()
        email = request.form.get('email').strip()
        phone = request.form.get('phone').strip()
        pwd = request.form.get('password')
        if User.query.filter_by(email=email).first():
            flash("Email already registered", "danger")
            return redirect(url_for('register'))
        user = User(name=name, email=email, phone=phone,
                    password_hash=generate_password_hash(pwd),
                    role='patient')
        db.session.add(user)
        db.session.commit()
        flash("Registered! Please login.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

# ----------------- ADMIN -----------------
def admin_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.user.role != 'admin':
            flash("Admin access required", "danger")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/admin/dashboard')
@login_required
@admin_required
def admin_dashboard():
    doctors = User.query.filter_by(role='doctor').all()
    patients = User.query.filter_by(role='patient').all()
    appointments = Appointment.query.all()
    upcoming = Appointment.query.filter(Appointment.status=='Booked').order_by(Appointment.date, Appointment.time).all()
    return render_template('admin_dashboard.html', doctors=doctors, patients=patients, appointments=appointments, upcoming=upcoming)
@app.route('/admin/add_doctor', methods=['GET', 'POST'])
@login_required
@admin_required
def add_doctor():
    if request.method == 'POST':
        email = request.form['email']
        name = request.form['name']
        password = request.form['password']
        specialization = request.form['specialization']

        # Check if email already exists
        existing_user = User.query.filter_by(email=email).first()
        if existing_user:
            flash('Doctor with this email already exists!', 'danger')
            return redirect(url_for('add_doctor'))

        new_doctor = User(
            email=email,
            name=name,
            role='doctor',
            password_hash=generate_password_hash(password),
            specialization=specialization
        )
        db.session.add(new_doctor)
        db.session.commit()
        flash('Doctor added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('add_doctor.html')
@app.route('/delete_doctor/<int:doctor_id>', methods=['POST'])
@login_required
@admin_required
def delete_doctor(doctor_id):
    doctor = User.query.filter_by(id=doctor_id, role='doctor').first()
    if not doctor:
        flash('Doctor not found!', 'danger')
        return redirect(url_for('admin_dashboard'))

    db.session.delete(doctor)
    db.session.commit()
    flash('Doctor deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))
@app.route('/delete_patient/<int:patient_id>', methods=['POST'])
@login_required
@admin_required
def delete_patient(patient_id):
    patient = User.query.filter_by(id=patient_id, role='patient').first()
    if not patient:
        flash('Patient not found!', 'danger')
        return redirect(url_for('admin_dashboard'))

    db.session.delete(patient)
    db.session.commit()
    flash('Patient deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))
@app.route('/delete_appointment/<int:appointment_id>', methods=['POST'])
@login_required
@admin_required
def delete_appointment(appointment_id):
    appointment = Appointment.query.get_or_404(appointment_id)
    db.session.delete(appointment)
    db.session.commit()
    flash('Appointment deleted successfully!', 'success')
    return redirect(url_for('admin_dashboard'))
@app.route('/add_patient', methods=['GET', 'POST'])
@login_required
@admin_required
def add_patient():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']

        # Hash the password before saving
        hashed_password = generate_password_hash(password)

        new_patient = User(
            name=name,
            email=email,
            password_hash=hashed_password,
            role='patient'
        )
        db.session.add(new_patient)
        db.session.commit()
        flash('✅ Patient added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    return render_template('add_patient.html')
@app.route('/add_appointment', methods=['GET', 'POST'])
@login_required
@admin_required
def add_appointment():
    if request.method == 'POST':
        doctor_id = request.form['doctor_id']
        patient_id = request.form['patient_id']
        date = request.form['date']
        time = request.form['time']
        
        new_appointment = Appointment(
            doctor_id=doctor_id,
            patient_id=patient_id,
            date=date,
            time=time,
            status='Booked'
        )
        db.session.add(new_appointment)
        db.session.commit()
        flash('Appointment added successfully!', 'success')
        return redirect(url_for('admin_dashboard'))

    doctors = User.query.filter_by(role='doctor').all()
    patients = User.query.filter_by(role='patient').all()
    return render_template('add_appointment.html', doctors=doctors, patients=patients)

@app.route('/admin/doctors', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_doctors():
    if request.method == 'POST':
        # add doctor
        name = request.form.get('name')
        email = request.form.get('email')
        specialization = request.form.get('specialization')
        pwd = request.form.get('password') or 'doctorpass'
        if User.query.filter_by(email=email).first():
            flash("Email exists", "danger")
            return redirect(url_for('admin_doctors'))
        doc = User(name=name, email=email, specialization=specialization, role='doctor', password_hash=generate_password_hash(pwd))
        db.session.add(doc)
        db.session.commit()
        flash("Doctor added", "success")
        return redirect(url_for('admin_doctors'))
    doctors = User.query.filter_by(role='doctor').all()
    return render_template('admin_doctors.html', doctors=doctors)

@app.route('/admin/doctors/edit/<int:doc_id>', methods=['GET','POST'])
@login_required
@admin_required
def admin_edit_doctor(doc_id):
    doc = User.query.get_or_404(doc_id)
    if request.method == 'POST':
        doc.name = request.form.get('name')
        doc.specialization = request.form.get('specialization')
        doc.phone = request.form.get('phone')
        db.session.commit()
        flash("Updated", "success")
        return redirect(url_for('admin_doctors'))
    return render_template('doctor_profile.html', doctor=doc, admin_edit=True)

@app.route('/admin/doctors/delete/<int:doc_id>')
@login_required
@admin_required
def admin_delete_doctor(doc_id):
    doc = User.query.get_or_404(doc_id)
    db.session.delete(doc)
    db.session.commit()
    flash("Deleted doctor", "info")
    return redirect(url_for('admin_doctors'))

@app.route('/admin/patients')
@login_required
@admin_required
def admin_patients():
    patients = User.query.filter_by(role='patient').all()
    return render_template('admin_patients.html', patients=patients)

@app.route('/admin/search', methods=['GET'])
@login_required
@admin_required
def admin_search():
    q = request.args.get('q','').strip()
    doctors = User.query.filter(User.role=='doctor', User.name.ilike(f'%{q}%') | User.specialization.ilike(f'%{q}%')).all()
    patients = User.query.filter(User.role=='patient', User.name.ilike(f'%{q}%') | User.email.ilike(f'%{q}%') | User.phone.ilike(f'%{q}%')).all()
    return render_template('admin_dashboard.html', doctors=len(doctors), patients=len(patients), appointments=0, search_results={'doctors':doctors,'patients':patients})

# ----------------- DOCTOR -----------------
def doctor_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.user.role != 'doctor':
            flash("Doctor access required", "danger")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/doctor')
@login_required
@doctor_required
def doctor_dashboard():
    doc = current_user.user
    # upcoming for next 7 days
    today = datetime.utcnow().date()
    week_end = today + timedelta(days=7)
    appointments = Appointment.query.filter_by(doctor_id=doc.id).filter(Appointment.status!='Cancelled').order_by(Appointment.date, Appointment.time).all()
    patients = {a.patient for a in appointments}
    return render_template('doctor_dashboard.html', appointments=appointments, patients=patients, doc=doc)

@app.route('/doctor/availability', methods=['GET','POST'])
@login_required
@doctor_required
def doctor_availability():
    doc = current_user.user
    message = ''
    if request.method == 'POST':
        # input: slots as newline separated "YYYY-MM-DD|HH:MM"
        raw = request.form.get('slots','').strip()
        slots = [line.strip() for line in raw.splitlines() if line.strip()]
        doc.set_availability(slots)
        db.session.commit()
        message = "Availability updated"
    slots = doc.get_availability()
    return render_template('doctor_profile.html', doctor=doc, availability=slots, message=message)

@app.route('/doctor/appointment/<int:apt_id>/complete', methods=['POST'])
@login_required
@doctor_required
def doctor_complete(apt_id):
    apt = Appointment.query.get_or_404(apt_id)
    if apt.doctor_id != current_user.user.id:
        flash("Not authorized", "danger")
        return redirect(url_for('doctor_dashboard'))
    apt.status = 'Completed'
    apt.diagnosis = request.form.get('diagnosis')
    apt.prescription = request.form.get('prescription')
    apt.notes = request.form.get('notes')
    db.session.commit()
    flash("Marked Completed and saved notes", "success")
    return redirect(url_for('doctor_dashboard'))

@app.route('/doctor/appointment/<int:apt_id>/cancel', methods=['POST'])
@login_required
@doctor_required
def doctor_cancel(apt_id):
    apt = Appointment.query.get_or_404(apt_id)
    if apt.doctor_id != current_user.user.id:
        flash("Not authorized", "danger")
        return redirect(url_for('doctor_dashboard'))
    apt.status = 'Cancelled'
    db.session.commit()
    flash("Appointment cancelled", "info")
    return redirect(url_for('doctor_dashboard'))

# ----------------- PATIENT -----------------
def patient_required(f):
    from functools import wraps
    @wraps(f)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated:
            return login_manager.unauthorized()
        if current_user.user.role != 'patient':
            flash("Patient access required", "danger")
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return wrapped

@app.route('/patient')
@login_required
@patient_required
def patient_dashboard():
    user = current_user.user
    # show departments/specializations
    specs = db.session.query(User.specialization).filter(User.role=='doctor').distinct().all()
    specs = [s[0] for s in specs if s[0]]
    today = datetime.utcnow().date()
    upcoming = Appointment.query.filter_by(patient_id=user.id).order_by(Appointment.date, Appointment.time).all()
    return render_template('patient_dashboard.html', specs=specs, upcoming=upcoming)

@app.route('/doctors')
@login_required
@patient_required
def doctors_list():
    specialization = request.args.get('specialization','').strip()
    if specialization:
        doctors = User.query.filter_by(role='doctor', specialization=specialization).all()
    else:
        doctors = User.query.filter_by(role='doctor').all()
    # compute availability for next 7 days
    next7 = [(datetime.utcnow().date() + timedelta(days=i)).isoformat() for i in range(7)]
    return render_template('doctors_list.html', doctors=doctors, next7=next7)

@app.route('/doctor/<int:doc_id>')
@login_required
@patient_required
def doctor_profile(doc_id):
    doc = User.query.get_or_404(doc_id)
    # availability slots in upcoming 7 days
    avail = doc.get_availability()
    next7 = [(datetime.utcnow().date() + timedelta(days=i)).isoformat() for i in range(7)]
    avail_upcoming = [s for s in avail if s.split('|')[0] in next7]
    return render_template('doctor_profile.html', doctor=doc, availability=avail_upcoming)

@app.route('/book/<int:doc_id>', methods=['GET','POST'])
@login_required
@patient_required
def book_appointment(doc_id):
    doc = User.query.get_or_404(doc_id)
    patient = current_user.user
    if request.method == 'POST':
        date = request.form.get('date')  # YYYY-MM-DD
        time = request.form.get('time')  # HH:MM
        # prevent double booking: same doctor, date, time with status Booked
        conflict = Appointment.query.filter_by(doctor_id=doc.id, date=date, time=time, status='Booked').first()
        if conflict:
            flash("Selected slot already booked", "danger")
            return redirect(url_for('doctor_profile', doc_id=doc.id))
        apt = Appointment(patient_id=patient.id, doctor_id=doc.id, date=date, time=time, status='Booked')
        db.session.add(apt)
        db.session.commit()
        flash("Appointment booked", "success")
        return redirect(url_for('patient_dashboard'))
    # show doctor's availability upcoming week
    avail = doc.get_availability()
    next7 = [(datetime.utcnow().date() + timedelta(days=i)).isoformat() for i in range(7)]
    avail_upcoming = [s for s in avail if s.split('|')[0] in next7]
    return render_template('book_appointment.html', doctor=doc, availability=avail_upcoming)

@app.route('/appointments')
@login_required
def appointment_list():
    user = current_user.user
    if user.role == 'patient':
        appts = Appointment.query.filter_by(patient_id=user.id).order_by(Appointment.date, Appointment.time).all()
    elif user.role == 'doctor':
        appts = Appointment.query.filter_by(doctor_id=user.id).order_by(Appointment.date, Appointment.time).all()
    else:
        appts = Appointment.query.order_by(Appointment.date, Appointment.time).all()
    return render_template('appointment_list.html', appointments=appts)

@app.route('/appointment/<int:apt_id>/cancel', methods=['POST'])
@login_required
def cancel_appointment(apt_id):
    apt = Appointment.query.get_or_404(apt_id)
    user = current_user.user
    if user.role == 'patient' and apt.patient_id != user.id:
        flash("Not authorized", "danger")
        return redirect(url_for('index'))
    # doctors and admin may cancel too
    apt.status = 'Cancelled'
    db.session.commit()
    flash("Appointment cancelled", "info")
    if user.role == 'patient':
        return redirect(url_for('patient_dashboard'))
    elif user.role == 'doctor':
        return redirect(url_for('doctor_dashboard'))
    else:
        return redirect(url_for('admin_dashboard'))

@app.route('/history/<int:patient_id>')
@login_required
def view_history(patient_id):
    user = current_user.user
    # patients can view only their own history, doctors can view their patients
    if user.role == 'patient' and user.id != patient_id:
        flash("Unauthorized", "danger")
        return redirect(url_for('index'))
    appts = Appointment.query.filter_by(patient_id=patient_id).filter(Appointment.status=='Completed').order_by(Appointment.date.desc()).all()
    patient = User.query.get_or_404(patient_id)
    return render_template('view_history.html', appointments=appts, patient=patient)

# ----------------- UTIL -----------------
@app.template_filter('shortdate')
def shortdate(s):
    return s

# ----------------- Run -----------------
if __name__ == '__main__':
    app.run(debug=True)
