from flask import Blueprint, render_template, request, redirect, url_for, flash
from model import db, Course, Exam, User, Slot, Booking
from Controllers.decorators import role_required
from datetime import datetime

admin_bp = Blueprint("admin", __name__, url_prefix = "/admin")

@admin_bp.route("/")
@role_required("admin")
def dashboard():
    stats = {
        "Courses": Course.query.count(),
        "Exams": Exam.query.count(),
        "Examiners": User.query.filter_by(role="examiner").count(),
        "Students": User.query.filter_by(role="student").count(),
        "Slots": Slot.query.count(),
        "Bookings": Booking.query.filter_by(status="Booked").count(),
    }
    pending = User.query.filter_by(role="examiner", is_approved=False).count()
    return render_template("admin/dashboard.html", stats=stats, pending=pending)

@admin_bp.route("/courses")
@role_required("admin")
def courses():
    all_courses = Course.query.order_by(Course.code).all()
    return render_template("admin/courses.html", courses = all_courses)

@admin_bp.route("/courses/new", methods = ["GET", "POST"])
@role_required("admin")
def new_course():
    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()

        if not code or not name:
            flash("Course code and name are required", "danger")
            return redirect(url_for("admin.new_course"))

        if Course.query.filter_by(code = code).first():
            flash(f"Course code {code} already exists", "danger")
            return redirect(url_for("admin.new_course"))

        db.session.add(Course(code = code, name = name, description = description))
        db.session.commit()
        flash(f"Course {code} created", "success")
        return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course = None)

@admin_bp.route("/courses/<int:course_id>/edit", methods = ["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    course = db.get_or_404(Course, course_id)

    if request.method == "POST":
        code = request.form.get("code", "").strip().upper()
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if not code or not name:
            flash("Course code and name are required", "danger")
            return redirect(url_for("admin.edit_course", course_id = course.id))

        clash = Course.query.filter(Course.code == code, Course.id != course.id).first()
        if clash:
            flash(f"Course code {code} is used by another course", "danger")
            return redirect(url_for("admin.edit_course", course_id = course.id))

        course.code = code
        course.name = name
        course.description = description
        course.status = status
        db.session.commit()
        flash(f"Course {code} updated", "success")
        return redirect(url_for("admin.courses"))

    return render_template("admin/course_form.html", course = course)

@admin_bp.route("/courses/<int:course_id>/delete", methods = ["POST"])
@role_required("admin")
def delete_course(course_id):
    course = db.get_or_404(Course, course_id)

    if course.exams:
        flash("Can't delete a course that has exams. Set it to Inactive instead.", "warning")
        return redirect(url_for("admin.courses"))

    db.session.delete(course)
    db.session.commit()
    flash(f"Course {course.code} deleted", "success")
    return redirect(url_for("admin.courses"))



EXAM_TYPES = ["Viva", "Practical", "Project Demo", "Assessment"]
EXAM_STATUSES = ["Draft", "Slot Creation", "Booking Open", "Closed", "Completed"]
DT_FORMAT = "%Y-%m-%dT%H:%M"

def parse_dt(value):
    try:
        return datetime.strptime(value, DT_FORMAT)
    except (ValueError, TypeError):
        return None

def read_exam_form():
    """Read + validate the exam form. Returns (data, error). error is None if valid."""
    f = request.form
    data = {
        "course_id": f.get("course_id", type = int),
        "name": f.get("name", "").strip(),
        "exam_type": f.get("exam_type", ""),
        "duration": f.get("duration", type = int),
        "max_score": f.get("max_score", type = int),
        "slot_start": parse_dt(f.get("slot_start")),
        "slot_end": parse_dt(f.get("slot_end")),
        "booking_start": parse_dt(f.get("booking_start")),
        "booking_end": parse_dt(f.get("booking_end")),
        "status": f.get("status", "Draft"),
    }

    if not data["name"] or not data["course_id"]:
        return data, "Exam name and course are required"
    if not db.session.get(Course, data["course_id"]):
        return data, "Selected course does not exist"
    if data["exam_type"] not in EXAM_TYPES:
        return data, "Invalid exam type"
    if data["status"] not in EXAM_STATUSES:
        return data, "Invalid status"
    if not data["duration"] or data["duration"] <= 0:
        return data, "Duration must be a positive number of minutes"
    if not data["max_score"] or data["max_score"] <= 0:
        return data, "Maximum marks must be positive"

    windows = ["slot_start", "slot_end", "booking_start", "booking_end"]
    if any(data[w] is None for w in windows):
        return data, "All four window dates are required"
    if data["slot_start"] >= data["slot_end"]:
        return data, "Slot creation must end after it starts"
    if data["booking_start"] >= data["booking_end"]:
        return data, "Booking must end after it starts"
    if data["slot_end"] > data["booking_start"]:
        return data, "Slot creation must end before booking opens"

    return data, None

def course_choices(current_course = None):
    """Active courses for the dropdown (+ the exam's current course even if inactive)."""
    choices = Course.query.filter_by(status = "Active").order_by(Course.code).all()
    if current_course and current_course not in choices:
        choices.append(current_course)
    return choices

@admin_bp.route("/exams")
@role_required("admin")
def exams():
    all_exams = Exam.query.order_by(Exam.slot_start.desc()).all()
    return render_template("admin/exams.html", exams = all_exams)

@admin_bp.route("/exams/new", methods = ["GET", "POST"])
@role_required("admin")
def new_exam():
    if request.method == "POST":
        data, error = read_exam_form()
        if error:
            flash(error, "danger")
            return redirect(url_for("admin.new_exam"))

        exam = Exam(**data)
        db.session.add(exam)
        db.session.commit()
        flash(f"Exam '{exam.name}' created", "success")
        return redirect(url_for("admin.exams"))

    return render_template("admin/exam_form.html", exam = None, courses = course_choices(),
                           types = EXAM_TYPES, statuses = EXAM_STATUSES, fmt = DT_FORMAT)

@admin_bp.route("/exams/<int:exam_id>/edit", methods = ["GET", "POST"])
@role_required("admin")
def edit_exam(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if request.method == "POST":
        data, error = read_exam_form()
        if error:
            flash(error, "danger")
            return redirect(url_for("admin.edit_exam", exam_id = exam.id))

        for field, value in data.items():
            setattr(exam, field, value)
        db.session.commit()
        flash(f"Exam '{exam.name}' updated", "success")
        return redirect(url_for("admin.exams"))

    return render_template("admin/exam_form.html", exam = exam, courses = course_choices(exam.course),
                           types = EXAM_TYPES, statuses = EXAM_STATUSES, fmt = DT_FORMAT)

@admin_bp.route("/exams/<int:exam_id>/delete", methods = ["POST"])
@role_required("admin")
def delete_exam(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if exam.slots:
        flash("Can't delete an exam that already has slots. Set it to Closed instead.", "warning")
        return redirect(url_for("admin.exams"))

    for rubric in exam.rubrics:
        db.session.delete(rubric)
    db.session.delete(exam)
    db.session.commit()
    flash(f"Exam '{exam.name}' deleted", "success")
    return redirect(url_for("admin.exams"))

