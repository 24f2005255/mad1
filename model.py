from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    username = db.Column(db.String(150), unique=True, nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    is_approved= db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)

class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(20), nullable=False, default='Active')
    exams = db.relationship("Exam", backref="course", lazy=True)

class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    name = db.Column(db.String(100), nullable=False)
    exam_type = db.Column(db.String(50), nullable=False)
    #status = db.Column(db.String(20), nullable=False, default='active')
    duration = db.Column(db.Integer, nullable=False)  # Duration in minutes
    max_score = db.Column(db.Integer, nullable=False)
    slot_start = db.Column(db.DateTime, nullable=False)
    slot_end = db.Column(db.DateTime, nullable=False)
    booking_start = db.Column(db.DateTime, nullable=False)
    booking_end = db.Column(db.DateTime, nullable=False)  # New field for exam status
    rubrics = db.relationship('Rubric', backref='exam', lazy=True)
    status = db.Column(db.String(20), nullable=False, default='Draft')  # New field for exam status
    slots = db.relationship("Slot", backref="exam", lazy=True)

class ExaminerProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'),unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    phone_number = db.Column(db.String(20), nullable=True)
    #name = db.Column(db.String(100), nullable=False)
    #email = db.Column(db.String(150), unique=True, nullable=False)
    #role = db.Column(db.String(50), nullable=False, default='examiner')
    #course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    user = db.relationship("User", backref=db.backref("examiner_profile", uselist=False))


class StudentProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'),unique=True, nullable=False)
    #name = db.Column(db.String(100), nullable=False)
    #email = db.Column(db.String(150), unique=True, nullable=False)
    #role = db.Column(db.String(50), nullable=False, default='student')
    roll_number = db.Column(db.String(20), unique=True, nullable=False)
    department = db.Column(db.String(100), nullable=False)
    #course_id = db.Column(db.Integer, db.ForeignKey('course.id'), nullable=False)
    user = db.relationship("User", backref=db.backref("student_profile", uselist=False))


class ExamExaminer(db.Model):
    __table_args__ = (db.UniqueConstraint("exam_id", "examiner_id"),)
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('examiner_profile.id'), nullable=False)
    exam = db.relationship("Exam", backref="examiner_links")
    examiner = db.relationship("ExaminerProfile", backref="assignments")

class Rubric(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    criteria = db.Column(db.String(200), nullable=False)
    weightage = db.Column(db.Float, nullable=False)
    max_marks = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text, nullable=True)

class Slot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    #student_id = db.Column(db.Integer, db.ForeignKey('student_profile.id'), nullable=False)
    examiner_id = db.Column(db.Integer, db.ForeignKey('examiner_profile.id'), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    capacity = db.Column(db.Integer, nullable=False)
    available_seats = db.Column(db.Integer, nullable=False)
    #exam_date = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), nullable=False, default='Available')  # New field for slot status
    examiner = db.relationship("ExaminerProfile", backref="slots")
    bookings = db.relationship("Booking", backref="slot", lazy=True)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('exam.id'), nullable=False)
    slot_id = db.Column(db.Integer, db.ForeignKey('slot.id'), nullable=False)
    student_id = db.Column(db.Integer, db.ForeignKey('student_profile.id'), nullable=False)
    booked_at = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), nullable=False, default='Booked')  # New field for booking status
    student = db.relationship("StudentProfile", backref="bookings")
    exam = db.relationship("Exam")
    evaluation = db.relationship("Evaluation", backref="booking", uselist=False)

class Evaluation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    booking_id = db.Column(db.Integer, db.ForeignKey('booking.id'),unique=True, nullable=False)
    description = db.Column(db.Text, nullable=True)
    #criteria = db.Column(db.String(200), nullable=False)
    total = db.Column(db.Float)
    is_published = db.Column(db.Boolean, default=False)
    evaluated_at = db.Column(db.DateTime, default=datetime.utcnow)
    scores = db.relationship("Score", backref="evaluation", lazy=True)


class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    evaluation_id = db.Column(db.Integer, db.ForeignKey('evaluation.id'), nullable=False)
    #student_id = db.Column(db.Integer, db.ForeignKey('student_profile.id'), nullable=False)
    rubric_id = db.Column(db.Integer, db.ForeignKey('rubric.id'), nullable=False)
    score = db.Column(db.Float, nullable=False)
    rubric = db.relationship("Rubric", backref="scores")
    __table_args__ = (db.UniqueConstraint("evaluation_id", "rubric_id"),)



