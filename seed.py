from app import app, db, User, Department
with app.app_context():
    db.create_all()
    data={'Cardiology':'Heart and cardiovascular care','Dermatology':'Skin, hair and nail care','Orthopedics':'Bone, joint and muscle care','Pediatrics':'Healthcare for children','General Medicine':'Primary and general health consultations','Surgery':'Surgical consultations and specialist care','Neurology':'Brain and nervous system care','Gynecology':'Women’s reproductive health'}
    for n,desc in data.items():
        if not Department.query.filter_by(name=n).first(): db.session.add(Department(name=n,description=desc))
    db.session.commit()
    if not User.query.filter_by(email='admin@mediflow.demo').first():
        u=User(name='MediFlow Administrator',email='admin@mediflow.demo',role='admin'); u.password='AdminDemo123!'; db.session.add(u)
    doctors=[('Dr. Ananya Rao','ananya@mediflow.demo','Cardiology','Cardiologist'),('Dr. Rahul Desai','rahul@mediflow.demo','Surgery','General Surgeon'),('Dr. Meera Shah','meera@mediflow.demo','Dermatology','Dermatologist'),('Dr. Arjun Nair','arjun@mediflow.demo','Orthopedics','Orthopedic Specialist'),('Dr. Kavya Iyer','kavya@mediflow.demo','Pediatrics','Pediatrician'),('Dr. Vivek Kumar','vivek@mediflow.demo','General Medicine','General Physician'),('Dr. Nisha Rao','nisha@mediflow.demo','Gynecology','Gynecologist'),('Dr. Sameer Kulkarni','sameer@mediflow.demo','Neurology','Neurologist')]
    for name,email,dept,spec in doctors:
        if not User.query.filter_by(email=email).first():
            d=Department.query.filter_by(name=dept).first(); u=User(name=name,email=email,role='doctor',department_id=d.id,specialization=spec); u.password='DoctorDemo123!'; db.session.add(u)
    db.session.commit()
    print('Database ready. Admin: admin@mediflow.demo / AdminDemo123!')
