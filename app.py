import os
from pathlib import Path
from datetime import date, datetime, timedelta
from functools import wraps
from sqlalchemy import func, or_
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash, check_password_hash

BASE = Path(__file__).resolve().parent
INSTANCE = BASE / 'instance'
INSTANCE.mkdir(exist_ok=True)
db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = 'login'
csrf = CSRFProtect()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(30), default='')
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default='patient')
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'))
    specialization = db.Column(db.String(120), default='')
    active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    @property
    def password(self): raise AttributeError('Password is write-only')
    @password.setter
    def password(self, value): self.password_hash = generate_password_hash(value)
    def verify(self, value): return check_password_hash(self.password_hash, value)

class Department(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.String(255), default='')
    active = db.Column(db.Boolean, default=True, nullable=False)

class Appointment(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    department_id = db.Column(db.Integer, db.ForeignKey('department.id'), nullable=False)
    visit_date = db.Column(db.Date, nullable=False)
    visit_time = db.Column(db.String(5), nullable=False)
    token_no = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.String(500), default='')
    status = db.Column(db.String(20), default='Booked', nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    patient = db.relationship('User', foreign_keys=[patient_id], backref='as_patient')
    doctor = db.relationship('User', foreign_keys=[doctor_id], backref='as_doctor')
    department = db.relationship('Department')

class Notice(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    message = db.Column(db.String(300), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    read = db.Column(db.Boolean, default=False, nullable=False)
    user = db.relationship('User', backref='notices')

@login_manager.user_loader
def load_user(uid): return db.session.get(User, int(uid))

def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapped(*a, **kw):
            if current_user.role not in roles: abort(403)
            return fn(*a, **kw)
        return wrapped
    return deco

def notice(uid, msg): db.session.add(Notice(user_id=uid, message=msg))
def create_app():
    app = Flask(__name__)
    app.config.update(SECRET_KEY=os.getenv('SECRET_KEY','dev-only-change-this-key-before-deployment'), SQLALCHEMY_DATABASE_URI='sqlite:///'+(INSTANCE/'mediflow_pro.db').as_posix(), SQLALCHEMY_TRACK_MODIFICATIONS=False, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
    db.init_app(app); login_manager.init_app(app); csrf.init_app(app)
    @app.context_processor
    def common():
        unread = Notice.query.filter_by(user_id=current_user.id, read=False).count() if current_user.is_authenticated else 0
        return {'today':date.today(), 'unread_count':unread}
    @app.route('/')
    def home():
        departments=Department.query.filter_by(active=True).order_by(Department.name).all()
        doctors=User.query.filter_by(role='doctor',active=True).order_by(User.name).limit(6).all()
        return render_template('home.html',departments=departments,doctors=doctors)
    @app.route('/register',methods=['GET','POST'])
    def register():
        if request.method=='POST':
            name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); password=request.form.get('password',''); phone=request.form.get('phone','').strip()
            if not name or not email or len(password)<8: flash('Enter your name and email; password must be at least 8 characters.','error')
            elif User.query.filter_by(email=email).first(): flash('Email already registered. Please log in.','error')
            else:
                u=User(name=name,email=email,phone=phone,role='patient'); u.password=password; db.session.add(u); db.session.commit(); login_user(u); flash('Account created successfully.','success'); return redirect(url_for('dashboard'))
        return render_template('auth.html',mode='register')
    @app.route('/login',methods=['GET','POST'])
    def login():
        if request.method=='POST':
            u=User.query.filter_by(email=request.form.get('email','').strip().lower(),active=True).first()
            if u and u.verify(request.form.get('password','')): login_user(u); return redirect(url_for('dashboard'))
            flash('Invalid credentials or inactive account.','error')
        return render_template('auth.html',mode='login')
    @app.post('/logout')
    @login_required
    def logout(): logout_user(); flash('Logged out.','success'); return redirect(url_for('home'))
    @app.route('/dashboard')
    @login_required
    def dashboard():
        if current_user.role=='admin':
            stats={'Patients':User.query.filter_by(role='patient').count(),'Doctors':User.query.filter_by(role='doctor').count(),'Appointments':Appointment.query.count(),'Departments':Department.query.count()}
            recent=Appointment.query.order_by(Appointment.created_at.desc()).limit(10).all()
            monthly=db.session.query(func.strftime('%Y-%m',Appointment.visit_date),func.count(Appointment.id)).group_by(func.strftime('%Y-%m',Appointment.visit_date)).order_by(func.strftime('%Y-%m',Appointment.visit_date)).all()
            return render_template('admin.html',stats=stats,recent=recent,monthly=monthly)
        if current_user.role=='doctor':
            appts=Appointment.query.filter_by(doctor_id=current_user.id).order_by(Appointment.visit_date,Appointment.visit_time).all()
            return render_template('doctor.html',appointments=appts)
        appts=Appointment.query.filter_by(patient_id=current_user.id).order_by(Appointment.visit_date.desc(),Appointment.visit_time.desc()).all()
        return render_template('patient.html',appointments=appts)
    @app.route('/doctors')
    def doctors():
        q=request.args.get('q','').strip(); dept=request.args.get('department',type=int)
        query=User.query.filter_by(role='doctor',active=True)
        if q: query=query.filter(or_(User.name.ilike(f'%{q}%'),User.specialization.ilike(f'%{q}%')))
        if dept: query=query.filter_by(department_id=dept)
        return render_template('doctors.html',doctors=query.order_by(User.name).all(),departments=Department.query.filter_by(active=True).all(),q=q,selected=dept)
    @app.route('/book/<int:doctor_id>',methods=['GET','POST'])
    @role_required('patient')
    def book(doctor_id):
        doctor=User.query.filter_by(id=doctor_id,role='doctor',active=True).first_or_404()
        if request.method=='POST':
            try: d=date.fromisoformat(request.form.get('visit_date',''))
            except ValueError: d=date.today()-timedelta(days=1)
            t=request.form.get('visit_time',''); allowed=['09:00','09:30','10:00','10:30','11:00','11:30','14:00','14:30','15:00','15:30','16:00']
            if d<date.today(): flash('Choose today or a future date.','error')
            elif t not in allowed: flash('Choose a valid time.','error')
            elif Appointment.query.filter_by(doctor_id=doctor.id,visit_date=d,visit_time=t).filter(Appointment.status!='Cancelled').first(): flash('That slot is already reserved. Choose another.','error')
            else:
                token=(db.session.query(func.max(Appointment.token_no)).filter_by(doctor_id=doctor.id,visit_date=d).scalar() or 0)+1
                a=Appointment(patient_id=current_user.id,doctor_id=doctor.id,department_id=doctor.department_id,visit_date=d,visit_time=t,token_no=token,reason=request.form.get('reason','').strip())
                db.session.add(a); notice(current_user.id,f'Appointment booked with {doctor.name} on {d:%d %b %Y} at {t}. Token #{token}.'); notice(doctor.id,f'New appointment: {current_user.name} on {d:%d %b %Y} at {t}.');
                try: db.session.commit(); flash(f'Appointment confirmed. Your queue token is #{token}.','success'); return redirect(url_for('dashboard'))
                except Exception: db.session.rollback(); flash('Could not reserve this slot. Refresh and try another time.','error')
        return render_template('book.html',doctor=doctor)
    @app.post('/appointment/<int:aid>/cancel')
    @role_required('patient')
    def cancel(aid):
        a=Appointment.query.filter_by(id=aid,patient_id=current_user.id).first_or_404()
        if a.status=='Booked': a.status='Cancelled'; notice(a.doctor_id,f'{current_user.name} cancelled appointment on {a.visit_date:%d %b %Y}.'); db.session.commit(); flash('Appointment cancelled.','success')
        return redirect(url_for('dashboard'))
    @app.post('/appointment/<int:aid>/status')
    @role_required('doctor','admin')
    def status(aid):
        a=Appointment.query.get_or_404(aid)
        if current_user.role=='doctor' and a.doctor_id!=current_user.id: abort(403)
        new=request.form.get('status')
        if new in ['Checked-in','In consultation','Completed','No-show'] and a.status not in ['Cancelled','Completed']:
            a.status=new; notice(a.patient_id,f'Your appointment status is now {new}.'); db.session.commit(); flash('Status updated.','success')
        return redirect(url_for('dashboard'))
    @app.route('/profile',methods=['GET','POST'])
    @login_required
    def profile():
        if request.method=='POST':
            current_user.name=request.form.get('name','').strip() or current_user.name; current_user.phone=request.form.get('phone','').strip()
            new=request.form.get('new_password','')
            if new and len(new)<8: flash('New password must be at least 8 characters.','error')
            else:
                if new: current_user.password=new
                db.session.commit(); flash('Profile updated.','success'); return redirect(url_for('profile'))
        return render_template('profile.html')
    @app.route('/notifications')
    @login_required
    def notifications():
        notes=Notice.query.filter_by(user_id=current_user.id).order_by(Notice.created_at.desc()).limit(50).all()
        for n in notes: n.read=True
        db.session.commit(); return render_template('notifications.html',notes=notes)
    # Admin management
    @app.route('/admin/doctors',methods=['GET','POST'])
    @role_required('admin')
    def manage_doctors():
        if request.method=='POST':
            name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); spec=request.form.get('specialization','').strip(); dept=request.form.get('department_id',type=int); pw=request.form.get('password','')
            if not name or not email or not dept or len(pw)<8: flash('Complete all fields; password must be 8+ characters.','error')
            elif User.query.filter_by(email=email).first(): flash('Email already exists.','error')
            else:
                u=User(name=name,email=email,role='doctor',specialization=spec,department_id=dept); u.password=pw; db.session.add(u); db.session.commit(); flash('Doctor added.','success'); return redirect(url_for('manage_doctors'))
        return render_template('manage_doctors.html',doctors=User.query.filter_by(role='doctor').order_by(User.name).all(),departments=Department.query.filter_by(active=True).all())
    @app.post('/admin/doctor/<int:uid>/toggle')
    @role_required('admin')
    def toggle_doctor(uid):
        u=User.query.filter_by(id=uid,role='doctor').first_or_404(); u.active=not u.active; db.session.commit(); flash('Doctor availability updated.','success'); return redirect(url_for('manage_doctors'))
    @app.route('/admin/departments',methods=['GET','POST'])
    @role_required('admin')
    def manage_departments():
        if request.method=='POST':
            name=request.form.get('name','').strip(); desc=request.form.get('description','').strip()
            if name and not Department.query.filter(func.lower(Department.name)==name.lower()).first(): db.session.add(Department(name=name,description=desc)); db.session.commit(); flash('Department added.','success')
            else: flash('Enter a new department name.','error')
            return redirect(url_for('manage_departments'))
        return render_template('departments.html',departments=Department.query.order_by(Department.name).all())
    @app.post('/admin/department/<int:did>/toggle')
    @role_required('admin')
    def toggle_department(did):
        d=Department.query.get_or_404(did); d.active=not d.active; db.session.commit(); flash('Department updated.','success'); return redirect(url_for('manage_departments'))
    @app.route('/admin/doctor/<int:uid>/edit', methods=['GET','POST'])
    @role_required('admin')
    def edit_doctor(uid):
        u=User.query.filter_by(id=uid,role='doctor').first_or_404()
        if request.method=='POST':
            name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); dept=request.form.get('department_id',type=int); spec=request.form.get('specialization','').strip(); phone=request.form.get('phone','').strip(); pw=request.form.get('password','')
            duplicate=User.query.filter(User.email==email,User.id!=u.id).first()
            if not name or not email or not dept or duplicate or not Department.query.get(dept): flash('Check the required fields, email uniqueness and department.','error')
            elif pw and len(pw)<8: flash('Password must be at least 8 characters.','error')
            else:
                u.name=name; u.email=email; u.department_id=dept; u.specialization=spec; u.phone=phone
                if pw: u.password=pw
                db.session.commit(); flash('Doctor details updated.','success'); return redirect(url_for('manage_doctors'))
        return render_template('edit_record.html',heading='Edit doctor',record=u,departments=Department.query.order_by(Department.name).all(),kind='doctor')

    @app.route('/admin/patient/<int:uid>/edit', methods=['GET','POST'])
    @role_required('admin')
    def edit_patient(uid):
        u=User.query.filter_by(id=uid,role='patient').first_or_404()
        if request.method=='POST':
            name=request.form.get('name','').strip(); email=request.form.get('email','').strip().lower(); phone=request.form.get('phone','').strip(); pw=request.form.get('password','')
            duplicate=User.query.filter(User.email==email,User.id!=u.id).first()
            if not name or not email or duplicate: flash('Name and a unique email are required.','error')
            elif pw and len(pw)<8: flash('Password must be at least 8 characters.','error')
            else:
                u.name=name; u.email=email; u.phone=phone
                if pw: u.password=pw
                db.session.commit(); flash('Patient details updated.','success'); return redirect(url_for('patients'))
        return render_template('edit_record.html',heading='Edit patient',record=u,departments=[],kind='patient')

    @app.post('/admin/patient/<int:uid>/toggle')
    @role_required('admin')
    def toggle_patient(uid):
        u=User.query.filter_by(id=uid,role='patient').first_or_404(); u.active=not u.active; db.session.commit(); flash('Patient account '+('activated.' if u.active else 'deactivated.'),'success'); return redirect(url_for('patients'))

    @app.route('/admin/department/<int:did>/edit', methods=['GET','POST'])
    @role_required('admin')
    def edit_department(did):
        d=Department.query.get_or_404(did)
        if request.method=='POST':
            name=request.form.get('name','').strip(); desc=request.form.get('description','').strip()
            duplicate=Department.query.filter(func.lower(Department.name)==name.lower(),Department.id!=d.id).first() if name else True
            if not name or duplicate: flash('Enter a unique department name.','error')
            else: d.name=name; d.description=desc; db.session.commit(); flash('Department updated.','success'); return redirect(url_for('manage_departments'))
        return render_template('edit_record.html',heading='Edit department',record=d,departments=[],kind='department')

    @app.post('/admin/department/<int:did>/delete')
    @role_required('admin')
    def delete_department(did):
        d=Department.query.get_or_404(did)
        used=User.query.filter_by(department_id=did).count() or Appointment.query.filter_by(department_id=did).count()
        if used: flash('This department is linked to doctors or appointment history. Deactivate it instead.','error')
        else: db.session.delete(d); db.session.commit(); flash('Department deleted.','success')
        return redirect(url_for('manage_departments'))

    @app.route('/admin/appointment/<int:aid>/edit', methods=['GET','POST'])
    @role_required('admin')
    def edit_appointment(aid):
        a=Appointment.query.get_or_404(aid)
        doctors=User.query.filter_by(role='doctor',active=True).order_by(User.name).all()
        patients=User.query.filter_by(role='patient',active=True).order_by(User.name).all()
        departments=Department.query.filter_by(active=True).order_by(Department.name).all()
        if request.method=='POST':
            patient_id=request.form.get('patient_id',type=int); doctor_id=request.form.get('doctor_id',type=int); dept_id=request.form.get('department_id',type=int); raw_date=request.form.get('visit_date',''); raw_time=request.form.get('visit_time',''); reason=request.form.get('reason','').strip()
            try: new_date=date.fromisoformat(raw_date)
            except ValueError: new_date=None
            doctor=User.query.filter_by(id=doctor_id,role='doctor',active=True).first()
            patient=User.query.filter_by(id=patient_id,role='patient',active=True).first()
            dept=Department.query.filter_by(id=dept_id,active=True).first()
            allowed=['09:00','09:30','10:00','10:30','11:00','11:30','14:00','14:30','15:00','15:30','16:00']
            conflict=Appointment.query.filter(Appointment.doctor_id==doctor_id,Appointment.visit_date==new_date,Appointment.visit_time==raw_time,Appointment.id!=a.id,Appointment.status!='Cancelled').first() if new_date and doctor else None
            if not patient or not doctor or not dept or doctor.department_id != dept.id or not new_date or new_date<date.today() or raw_time not in allowed or conflict: flash('Check patient, doctor, department, future date and available time slot.','error')
            else:
                a.patient_id=patient.id; a.doctor_id=doctor.id; a.department_id=dept.id; a.visit_date=new_date; a.visit_time=raw_time; a.reason=reason
                notice(patient.id,f'Your appointment was updated by the hospital: {new_date:%d %b %Y} at {raw_time}.')
                db.session.commit(); flash('Appointment updated.','success'); return redirect(url_for('all_appointments'))
        return render_template('edit_record.html',heading='Edit appointment',record=a,departments=departments,doctors=doctors,patients=patients,kind='appointment')

    @app.post('/admin/appointment/<int:aid>/cancel')
    @role_required('admin')
    def admin_cancel_appointment(aid):
        a=Appointment.query.get_or_404(aid)
        if a.status!='Cancelled': a.status='Cancelled'; notice(a.patient_id,'Your appointment was cancelled by the hospital administrator.'); db.session.commit(); flash('Appointment cancelled; history retained.','success')
        return redirect(url_for('all_appointments'))

    @app.post('/admin/appointment/<int:aid>/status')
    @role_required('admin')
    def admin_appointment_status(aid):
        a=Appointment.query.get_or_404(aid); new=request.form.get('status')
        if new in ['Booked','Checked-in','In consultation','Completed','No-show','Cancelled']:
            a.status=new; notice(a.patient_id,f'Your appointment status was updated to {new}.'); db.session.commit(); flash('Appointment status updated.','success')
        else: flash('Invalid appointment status.','error')
        return redirect(url_for('all_appointments'))

    @app.route('/admin/patients')
    @role_required('admin')
    def patients():
        q=request.args.get('q','').strip(); query=User.query.filter_by(role='patient')
        if q: query=query.filter(or_(User.name.ilike(f'%{q}%'),User.email.ilike(f'%{q}%')))
        return render_template('patients.html',patients=query.order_by(User.name).all(),q=q)
    @app.route('/admin/appointments')
    @role_required('admin')
    def all_appointments():
        status_filter=request.args.get('status',''); q=Appointment.query
        if status_filter: q=q.filter_by(status=status_filter)
        return render_template('all_appointments.html',appointments=q.order_by(Appointment.visit_date.desc(),Appointment.visit_time).all(),selected=status_filter)
    @app.errorhandler(403)
    def forbidden(e): return render_template('message.html',title='Access denied',message='You do not have permission to access this page.'),403
    @app.errorhandler(404)
    def not_found(e): return render_template('message.html',title='Not found',message='The requested page or record does not exist.'),404
    with app.app_context(): db.create_all()
    return app

app=create_app()
if __name__=='__main__': app.run(debug=True)
