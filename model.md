from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False)          # "admin" / "examiner" / "student"
    is_active_user = db.Column(db.Boolean, default=True)     # admin can deactivate
    is_approved = db.Column(db.Boolean, default=False)       # examiners need approval
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, pw):
        self.password_hash = generate_password_hash(pw)

    def check_password(self, pw):
        return check_password_hash(self.password_hash, pw)


class Course(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(20), default="Active")      # Active / Inactive

    exams = db.relationship("Exam", backref="course", lazy=True)


class Exam(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    course_id = db.Column(db.Integer, db.ForeignKey("course.id"), nullable=False)
    name = db.Column(db.String(150), nullable=False)
    exam_type = db.Column(db.String(30), nullable=False)     # Viva / Practical / Project Demo / Assessment
    duration = db.Column(db.Integer, nullable=False)         # minutes
    max_marks = db.Column(db.Integer, nullable=False)
    slot_start = db.Column(db.DateTime)                       # slot creation window
    slot_end = db.Column(db.DateTime)
    booking_start = db.Column(db.DateTime)                    # booking window
    booking_end = db.Column(db.DateTime)
    status = db.Column(db.String(20), default="Draft")        # Draft / Slot Creation / Booking Open / Closed / Completed

    rubrics = db.relationship("Rubric", backref="exam", lazy=True)
    slots = db.relationship("Slot", backref="exam", lazy=True)

    class ExaminerProfile(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    # TODO: user_id → FK to user.id, unique=True (one profile per user)
    # TODO: department (String), phone (String)
    # TODO: relationship to User with backref="examiner_profile", uselist=False


class StudentProfile(db.Model):
    # TODO: same pattern as ExaminerProfile
    # fields: user_id (FK, unique), roll_no (String, unique), phone
    pass


class ExamExaminer(db.Model):
    # TODO: id, exam_id (FK), examiner_id (FK → user.id)
    # TODO: __table_args__ UniqueConstraint on (exam_id, examiner_id)
    # TODO: relationships: exam, examiner
    pass


class Rubric(db.Model):
    # TODO: id, exam_id (FK), criterion (String), max_marks (Integer),
    #       weightage (Float), description (Text)
    # (relationship to Exam already exists via backref in Exam)
    pass


class Slot(db.Model):
    # TODO: id, exam_id (FK), examiner_id (FK → user.id)
    # TODO: date (Date), start_time (Time), end_time (Time)
    # TODO: capacity (Integer), available_seats (Integer), status default "Available"
    # TODO: relationship examiner → User
    # TODO: relationship bookings → Booking, backref="slot"
    pass


class Booking(db.Model):
    # TODO: id, student_id (FK → user.id), slot_id (FK), exam_id (FK)
    # TODO: booked_at (DateTime, default utcnow), status default "Booked"
    # TODO: relationships: student → User, exam → Exam
    # TODO: evaluation → Evaluation, backref="booking", uselist=False
    pass


class Evaluation(db.Model):
    # TODO: id, booking_id (FK, unique=True), remarks (Text),
    #       total (Float), is_published (Boolean default False),
    #       evaluated_at (DateTime)
    # TODO: scores → Score, backref="evaluation"
    pass


class Score(db.Model):
    # TODO: id, evaluation_id (FK), rubric_id (FK), marks (Float)
    # TODO: relationship rubric → Rubric
    pass