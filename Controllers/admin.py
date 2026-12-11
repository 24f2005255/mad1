from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from model import db, Course, Exam, User, Slot, Booking, Rubric, ExaminerProfile, ExamExaminer, StudentProfile
from sqlalchemy import or_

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
        "Bookings": Booking.query.count(),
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
    q = request.args.get("q", "").strip()
    query = Exam.query.join(Course)
    if q:
        like = f"%{q}%"
        conditions = [Exam.name.ilike(like), Course.code.ilike(like), Course.name.ilike(like)]
        if q.isdigit():
            conditions.append(Exam.id == int(q))
        query = query.filter(or_(*conditions))
    all_exams = query.order_by(Exam.slot_start.desc()).all()
    return render_template("admin/exams.html", exams = all_exams, q = q)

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
#rubric

def read_rubric_form(exam, current_rubric = None):
    """Read + validate a rubric form for this exam. Returns (data, error)."""
    f = request.form
    data = {
        "criteria": f.get("criteria", "").strip(),
        "max_marks": f.get("max_marks", type = int),
        "weightage": f.get("weightage", type = float),
        "description": f.get("description", "").strip(),
    }

    if not data["criteria"]:
        return data, "Criterion name is required"
    if not data["max_marks"] or data["max_marks"] <= 0:
        return data, "Max marks must be a positive whole number"
    if data["weightage"] is None or data["weightage"] <= 0:
        return data, "Weightage must be a positive number"

    others = sum(r.weightage for r in exam.rubrics if r is not current_rubric)
    if others + data["weightage"] > 100:
        return data, f"Total weightage would be {others + data['weightage']:g}%. It can't exceed 100%"

    return data, None

@admin_bp.route("/exams/<int:exam_id>/rubrics", methods = ["GET", "POST"])
@role_required("admin")
def rubrics(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if request.method == "POST":
        data, error = read_rubric_form(exam)
        if error:
            flash(error, "danger")
            return redirect(url_for("admin.rubrics", exam_id = exam.id))

        db.session.add(Rubric(exam_id = exam.id, **data))
        db.session.commit()
        flash(f"Criterion '{data['criteria']}' added", "success")
        return redirect(url_for("admin.rubrics", exam_id = exam.id))

    total = sum(r.weightage for r in exam.rubrics)
    return render_template("admin/rubrics.html", exam = exam, total = total)

@admin_bp.route("/rubrics/<int:rubric_id>/edit", methods = ["GET", "POST"])
@role_required("admin")
def edit_rubric(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    exam = rubric.exam

    if rubric.scores:
        flash("This criterion has already been used in evaluations and can't be changed", "warning")
        return redirect(url_for("admin.rubrics", exam_id = exam.id))

    if request.method == "POST":
        data, error = read_rubric_form(exam, current_rubric = rubric)
        if error:
            flash(error, "danger")
            return redirect(url_for("admin.edit_rubric", rubric_id = rubric.id))

        for field, value in data.items():
            setattr(rubric, field, value)
        db.session.commit()
        flash(f"Criterion '{rubric.criteria}' updated", "success")
        return redirect(url_for("admin.rubrics", exam_id = exam.id))

    return render_template("admin/rubric_form.html", rubric = rubric, exam = exam)

@admin_bp.route("/rubrics/<int:rubric_id>/delete", methods = ["POST"])
@role_required("admin")
def delete_rubric(rubric_id):
    rubric = db.get_or_404(Rubric, rubric_id)
    exam_id = rubric.exam_id

    if rubric.scores:
        flash("This criterion has already been used in evaluations and can't be deleted", "warning")
        return redirect(url_for("admin.rubrics", exam_id = exam_id))

    db.session.delete(rubric)
    db.session.commit()
    flash("Criterion deleted", "success")
    return redirect(url_for("admin.rubrics", exam_id = exam_id))

def get_examiner_or_404(user_id):
    user = db.get_or_404(User, user_id)
    if user.role != "examiner":
        abort(404)
    return user

@admin_bp.route("/examiners")
@role_required("admin")
def examiners():
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role = "examiner")
    if q:
        like = f"%{q}%"
        conditions = [User.name.ilike(like), User.username.ilike(like), User.email.ilike(like)]
        if q.isdigit():
            conditions.append(User.id == int(q))
        query = query.filter(or_(*conditions))
    all_examiners = query.order_by(User.is_approved, User.name).all()
    return render_template("admin/examiners.html", examiners = all_examiners, q = q)

@admin_bp.route("/examiners/<int:user_id>/approve", methods = ["POST"])
@role_required("admin")
def approve_examiner(user_id):
    user = get_examiner_or_404(user_id)
    user.is_approved = True
    db.session.commit()
    flash(f"{user.name} approved", "success")
    return redirect(url_for("admin.examiners"))

@admin_bp.route("/examiners/<int:user_id>/toggle-active", methods = ["POST"])
@role_required("admin")
def toggle_examiner(user_id):
    user = get_examiner_or_404(user_id)
    user.is_active = not user.is_active
    db.session.commit()
    state = "reactivated" if user.is_active else "deactivated"
    flash(f"{user.name} {state}", "info")
    return redirect(url_for("admin.examiners"))

@admin_bp.route("/exams/<int:exam_id>/examiners", methods = ["GET", "POST"])
@role_required("admin")
def exam_examiners(exam_id):
    exam = db.get_or_404(Exam, exam_id)

    if request.method == "POST":
        profile_id = request.form.get("examiner_id", type = int)
        profile = db.session.get(ExaminerProfile, profile_id) if profile_id else None

        if not profile or not profile.user.is_approved or not profile.user.is_active:
            flash("Select an approved, active examiner", "danger")
            return redirect(url_for("admin.exam_examiners", exam_id = exam.id))

        if ExamExaminer.query.filter_by(exam_id = exam.id, examiner_id = profile.id).first():
            flash(f"{profile.user.name} is already assigned", "warning")
            return redirect(url_for("admin.exam_examiners", exam_id = exam.id))

        db.session.add(ExamExaminer(exam_id = exam.id, examiner_id = profile.id))
        db.session.commit()
        flash(f"{profile.user.name} assigned to {exam.name}", "success")
        return redirect(url_for("admin.exam_examiners", exam_id = exam.id))

    assigned_ids = {link.examiner_id for link in exam.examiner_links}
    eligible = (ExaminerProfile.query.join(User)
                .filter(User.is_approved == True, User.is_active == True)
                .order_by(User.name).all())
    available = [p for p in eligible if p.id not in assigned_ids]
    return render_template("admin/exam_examiners.html", exam = exam, available = available)

@admin_bp.route("/assignments/<int:link_id>/remove", methods = ["POST"])
@role_required("admin")
def remove_assignment(link_id):
    link = db.get_or_404(ExamExaminer, link_id)
    exam_id = link.exam_id

    if Slot.query.filter_by(exam_id = link.exam_id, examiner_id = link.examiner_id).first():
        flash("This examiner already created slots for this exam. Reassign bookings first.", "warning")
        return redirect(url_for("admin.exam_examiners", exam_id = exam_id))

    db.session.delete(link)
    db.session.commit()
    flash("Examiner removed from exam", "success")
    return redirect(url_for("admin.exam_examiners", exam_id = exam_id))


# ---------- view-only pages: students, slots, bookings ----------

@admin_bp.route("/students")
@role_required("admin")
def students():
    q = request.args.get("q", "").strip()
    query = User.query.filter_by(role = "student").outerjoin(StudentProfile)
    if q:
        like = f"%{q}%"
        conditions = [User.name.ilike(like), User.username.ilike(like),
                      User.email.ilike(like), StudentProfile.roll_number.ilike(like)]
        if q.isdigit():
            conditions.append(User.id == int(q))
        query = query.filter(or_(*conditions))
    all_students = query.order_by(User.name).all()
    return render_template("admin/students.html", students = all_students, q = q)

@admin_bp.route("/slots")
@role_required("admin")
def all_slots():
    q = request.args.get("q", "").strip()
    query = (Slot.query.join(Exam).join(ExaminerProfile, Slot.examiner_id == ExaminerProfile.id)
             .join(User, ExaminerProfile.user_id == User.id))
    if q:
        like = f"%{q}%"
        conditions = [Exam.name.ilike(like), User.name.ilike(like)]
        if q.isdigit():
            conditions.append(Slot.id == int(q))
        query = query.filter(or_(*conditions))
    slots = query.order_by(Slot.start_time.desc()).all()
    return render_template("admin/slots.html", slots = slots, q = q)

@admin_bp.route("/bookings")
@role_required("admin")
def all_bookings():
    q = request.args.get("q", "").strip()
    query = (Booking.query.join(Exam).join(StudentProfile, Booking.student_id == StudentProfile.id)
             .join(User, StudentProfile.user_id == User.id))
    if q:
        like = f"%{q}%"
        conditions = [Exam.name.ilike(like), User.name.ilike(like), StudentProfile.roll_number.ilike(like)]
        if q.isdigit():
            conditions.append(Booking.id == int(q))
        query = query.filter(or_(*conditions))
    bookings = query.order_by(Booking.booked_at.desc()).all()
    return render_template("admin/bookings.html", bookings = bookings, q = q)
