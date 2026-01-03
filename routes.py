from flask import Blueprint, render_template, url_for, flash, redirect, request, abort
from datetime import datetime
from extensions import db, bcrypt
from models import User, DoctorProfile, Appointment
from flask_login import login_user, current_user, logout_user, login_required

main_routes = Blueprint('main', __name__)

# --- Authentication Routes ---

@main_routes.route("/")
@main_routes.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('main.admin_dashboard'))
        elif current_user.role == 'doctor':
            return redirect(url_for('main.doctor_dashboard'))
        else:
            return redirect(url_for('main.patient_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        # Hardcoded Admin Check
        if username == 'admin' and password == 'admin123':
            # Check if admin exists in DB, if not create
            user = User.query.filter_by(username='admin').first()
            if not user:
                hashed_password = bcrypt.generate_password_hash('admin123').decode('utf-8')
                user = User(username='admin', password=hashed_password, role='admin')
                db.session.add(user)
                db.session.commit()
            
            login_user(user)
            return redirect(url_for('main.admin_dashboard'))
            
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            if user.role == 'admin':
                 return redirect(url_for('main.admin_dashboard'))
            elif user.role == 'doctor':
                 return redirect(url_for('main.doctor_dashboard'))
            else:
                 return redirect(url_for('main.patient_dashboard'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'danger')
            
    return render_template('login.html')

@main_routes.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.patient_dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
             flash('Passwords do not match!', 'danger')
             return redirect(url_for('main.register'))
             
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Username already exists. Please choose a different one.', 'danger')
            return redirect(url_for('main.register'))
            
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        user = User(username=username, password=hashed_password, role='patient')
        db.session.add(user)
        db.session.commit()
        flash('Your account has been created! You are now able to log in', 'success')
        return redirect(url_for('main.login'))
        
    return render_template('register.html')

@main_routes.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('main.login'))

# --- Admin Routes ---

@main_routes.route("/admin/dashboard", methods=['GET', 'POST'])
@login_required
def admin_dashboard():
    if current_user.role != 'admin':
        abort(403)
        
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        specialization = request.form.get('specialization')
        location = request.form.get('location')
        
        # Validation checks
        existing_user = User.query.filter_by(username=username).first()
        if existing_user:
            flash('Doctor username already exists!', 'danger')
        else:
            hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
            user = User(username=username, password=hashed_password, role='doctor')
            db.session.add(user)
            db.session.commit() # Commit to get ID
            
            doctor_profile = DoctorProfile(user_id=user.id, specialization=specialization, location=location)
            db.session.add(doctor_profile)
            db.session.commit()
            flash('Doctor registered successfully!', 'success')
            
    doctors = DoctorProfile.query.all()
    return render_template('admin_dashboard.html', doctors=doctors)

# --- Doctor Routes ---

@main_routes.route("/doctor/dashboard", methods=['GET', 'POST'])
@login_required
def doctor_dashboard():
    if current_user.role != 'doctor':
        abort(403)
        
    doctor_profile = DoctorProfile.query.filter_by(user_id=current_user.id).first()
    appointments = Appointment.query.filter_by(doctor_id=doctor_profile.id).order_by(Appointment.date_created.desc()).all()
    
    return render_template('doctor_dashboard.html', appointments=appointments)

@main_routes.route("/doctor/appointment/<int:appointment_id>/action", methods=['POST'])
@login_required
def appointment_action(appointment_id):
    if current_user.role != 'doctor':
        abort(403)
        
    appointment = Appointment.query.get_or_404(appointment_id)
    # Ensure this appointment belongs to the current doctor
    doctor_profile = DoctorProfile.query.filter_by(user_id=current_user.id).first()
    if appointment.doctor_id != doctor_profile.id:
        abort(403)
        
    action = request.form.get('action') # 'approve' or 'deny'
    
    if action == 'approve':
        appointment.status = 'Approved'
        # Set time if provided
        time_str = request.form.get('time')
        if time_str:
            try:
                # Expecting format like 2023-10-27T14:30
                appointment.appointment_time = datetime.strptime(time_str, '%Y-%m-%dT%H:%M')
            except ValueError:
                pass # Or handle error
        flash('Appointment approved!', 'success')
    elif action == 'deny':
        appointment.status = 'Denied'
        flash('Appointment denied.', 'info')
        
    db.session.commit()
    return redirect(url_for('main.doctor_dashboard'))

# --- Patient Routes ---

@main_routes.route("/patient/dashboard", methods=['GET', 'POST'])
@login_required
def patient_dashboard():
    if current_user.role != 'patient':
        abort(403)
    
    doctors = []
    search_query = request.args.get('search')
    if search_query:
        # Search by Location or ID (Username is roughly ID for simplicity, or Doctor ID)
        # The prompt says "searching his id else the location"
        # Let's search location or doctor username
        
        # Join User and DoctorProfile
        doctors = db.session.query(DoctorProfile).join(User).filter(
            (DoctorProfile.location.ilike(f'%{search_query}%')) | 
            (User.username.ilike(f'%{search_query}%'))
        ).all()
        
    my_appointments = Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.date_created.desc()).all()
    
    return render_template('patient_dashboard.html', doctors=doctors, my_appointments=my_appointments, search_query=search_query)

@main_routes.route("/patient/book/<int:doctor_id>", methods=['GET', 'POST'])
@login_required
def book_appointment(doctor_id):
    if current_user.role != 'patient':
        abort(403)
        
    doctor = DoctorProfile.query.get_or_404(doctor_id)
    
    if request.method == 'POST':
        description = request.form.get('description')
        appointment = Appointment(
            patient_id=current_user.id,
            doctor_id=doctor.id,
            description=description
        )
        db.session.add(appointment)
        db.session.commit()
        flash('Appointment request sent!', 'success')
        return redirect(url_for('main.patient_dashboard'))
        
    return render_template('book_appointment.html', doctor=doctor)
