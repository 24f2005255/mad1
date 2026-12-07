from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from Controllers.decorators import role_required
from model import db, Exam, Slot, Booking, ExamExaminer, Evaluation, Score

examiner_bp = Blueprint("examiner", __name__, url_prefix="/examiner")

DT_FORMAT = "%Y-%m-%dT%H:%M"

def my_profile():
    return current_user.examiner_profile

def assigned_exam_or_403(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    link = ExamExaminer.query.filter_by(exam_id=exam.id, examiner_id=my_profile().id).first()
    if not link:
        abort(403)
    return exam

def my_slot_or_403(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    if slot.examiner_id != my_profile().id:
        abort(403)
    return slot

def slot_creation_open(exam):
    now = datetime.now()
    return exam.status == "Slot Creation" and exam.slot_start <= now <= exam.slot_end

def slot_editable(slot):
    return datetime.now() < slot.exam.booking_start and not slot.bookings

def parse_dt(value):
    try:
        return datetime.strptime(value, DT_FORMAT)
    except (ValueError, TypeError):
        return None

def read_slot_form(exam, current_slot=None):
    f = request.form
    data = {
        "start_time": parse_dt(f.get("start_time")),
        "end_time": parse_dt(f.get("end_time")),
        "capacity": f.get("capacity", type=int),
    }

    if not data["start_time"] or not data["end_time"]:
        return data, "Start and end time are required"
    if data["start_time"] >= data["end_time"]:
        return data, "Slot must end after it starts"

    length = (data["end_time"] - data["start_time"]).total_seconds() / 60
    if length < exam.duration:
        return data, f"Slot is {length:g} min but the exam needs at least {exam.duration} min"

    if data["start_time"] < exam.booking_end:
        return data, "Slots must take place after booking closes (" + exam.booking_end.strftime("%d %b %H:%M") + ")"

    if not data["capacity"] or not (1 <= data["capacity"] <= 100):
        return data, "Capacity must be between 1 and 100"

    overlap = Slot.query.filter(
        Slot.examiner_id == my_profile().id,
        Slot.status != "Cancelled",
        Slot.start_time < data["end_time"],
        Slot.end_time > data["start_time"],
    )
    if current_slot:
        overlap = overlap.filter(Slot.id != current_slot.id)
    if overlap.first():
        return data, "This overlaps with another of your slots"

    return data, None

@examiner_bp.route("/")
@role_required("examiner")
def dashboard():
    profile = my_profile()
    my_bookings = Booking.query.join(Slot).filter(Slot.examiner_id == profile.id,
                                                   Booking.status != "Cancelled")
    stats = {
        "Assigned exams": len(profile.assignments),
        "Slots created": Slot.query.filter_by(examiner_id=profile.id).count(),
        "Students booked": my_bookings.count(),
        "Pending evaluations": my_bookings.filter(~Booking.evaluation.has()).count(),
    }
    upcoming = (Slot.query.filter(Slot.examiner_id == profile.id,
                                  Slot.start_time >= datetime.now(),
                                  Slot.status != "Cancelled")
                .order_by(Slot.start_time).limit(5).all())
    return render_template("examiner/dashboard.html", stats=stats, upcoming=upcoming)

@examiner_bp.route("/exams")
@role_required("examiner")
def exams():
    links = my_profile().assignments
    return render_template("examiner/exams.html", links=links,
                           slot_creation_open=slot_creation_open)

@examiner_bp.route("/exams/<int:exam_id>/slots", methods=["GET", "POST"])
@role_required("examiner")
def slots(exam_id):
    exam = assigned_exam_or_403(exam_id)
    is_open = slot_creation_open(exam)

    if request.method == "POST":
        if not is_open:
            flash("Slot creation is closed for this exam", "danger")
            return redirect(url_for("examiner.slots", exam_id=exam.id))

        data, error = read_slot_form(exam)
        if error:
            flash(error, "danger")
            return redirect(url_for("examiner.slots", exam_id=exam.id))

        db.session.add(Slot(exam_id=exam.id, examiner_id=my_profile().id,
                            available_seats=data["capacity"], **data))
        db.session.commit()
        flash("Slot created", "success")
        return redirect(url_for("examiner.slots", exam_id=exam.id))

    my_slots = (Slot.query.filter_by(exam_id=exam.id, examiner_id=my_profile().id)
                .order_by(Slot.start_time).all())
    return render_template("examiner/slots.html", exam=exam, slots=my_slots, is_open=is_open,
                           slot_editable=slot_editable, fmt=DT_FORMAT)

@examiner_bp.route("/slots/<int:slot_id>/edit", methods=["GET", "POST"])
@role_required("examiner")
def edit_slot(slot_id):
    slot = my_slot_or_403(slot_id)
    exam = slot.exam

    if not slot_editable(slot):
        flash("Slots can't be changed once booking has started or students have booked", "warning")
        return redirect(url_for("examiner.slots", exam_id=exam.id))

    if request.method == "POST":
        data, error = read_slot_form(exam, current_slot=slot)
        if error:
            flash(error, "danger")
            return redirect(url_for("examiner.edit_slot", slot_id=slot.id))

        slot.start_time = data["start_time"]
        slot.end_time = data["end_time"]
        slot.capacity = data["capacity"]
        slot.available_seats = data["capacity"]
        db.session.commit()
        flash("Slot updated", "success")
        return redirect(url_for("examiner.slots", exam_id=exam.id))

    return render_template("examiner/slot_form.html", slot=slot, exam=exam, fmt=DT_FORMAT)

@examiner_bp.route("/slots/<int:slot_id>/delete", methods=["POST"])
@role_required("examiner")
def delete_slot(slot_id):
    slot = my_slot_or_403(slot_id)
    exam_id = slot.exam_id

    if not slot_editable(slot):
        flash("Slots can't be removed once booking has started or students have booked", "warning")
        return redirect(url_for("examiner.slots", exam_id=exam_id))

    db.session.delete(slot)
    db.session.commit()
    flash("Slot removed", "success")
    return redirect(url_for("examiner.slots", exam_id=exam_id))

@examiner_bp.route("/slots/<int:slot_id>/students")
@role_required("examiner")
def slot_students(slot_id):
    slot = my_slot_or_403(slot_id)
    bookings = [b for b in slot.bookings if b.status != "Cancelled"]
    return render_template("examiner/slot_students.html", slot=slot, bookings=bookings)

# ---------- evaluation ----------

def my_booking_or_403(booking_id):
    booking = db.get_or_404(Booking, booking_id)
    if booking.slot.examiner_id != my_profile().id:
        abort(403)
    return booking


def compute_total(exam, marks):
    percent = sum(marks[r.id] / r.max_marks * r.weightage for r in exam.rubrics)
    return round(percent * exam.max_score / 100, 2)


@examiner_bp.route("/evaluations")
@role_required("examiner")
def evaluations():
    my_bookings = (Booking.query.join(Slot)
                   .filter(Slot.examiner_id == my_profile().id, Booking.status != "Cancelled")
                   .order_by(Slot.start_time).all())
    return render_template("examiner/evaluations.html", bookings=my_bookings)


@examiner_bp.route("/bookings/<int:booking_id>/evaluate", methods=["GET", "POST"])
@role_required("examiner")
def evaluate(booking_id):
    booking = my_booking_or_403(booking_id)
    exam = booking.exam
    evaluation = booking.evaluation
    rubrics = exam.rubrics
    back = redirect(url_for("examiner.evaluations"))

    if booking.status == "Cancelled":
        flash("This booking was cancelled", "warning")
        return back
    if not rubrics or abs(sum(r.weightage for r in rubrics) - 100) > 0.01:
        flash("This exam's rubric is incomplete (weightage must total 100%). Ask the admin.", "danger")
        return back
    if evaluation and evaluation.is_published:
        flash("This result is already published and locked", "info")
        return back

    if request.method == "POST":
        marks = {}
        for r in rubrics:
            value = request.form.get(f"score_{r.id}", type=float)
            if value is None or not (0 <= value <= r.max_marks):
                flash(f"{r.criteria}: enter marks between 0 and {r.max_marks}", "danger")
                return redirect(url_for("examiner.evaluate", booking_id=booking.id))
            marks[r.id] = value

        if evaluation is None:
            evaluation = Evaluation(booking_id=booking.id)
            db.session.add(evaluation)
            db.session.flush()

        existing = {s.rubric_id: s for s in evaluation.scores}
        for rubric_id, value in marks.items():
            if rubric_id in existing:
                existing[rubric_id].score = value
            else:
                db.session.add(Score(evaluation_id=evaluation.id, rubric_id=rubric_id, score=value))

        publish = request.form.get("action") == "publish"
        evaluation.total = compute_total(exam, marks)
        evaluation.description = request.form.get("remarks", "").strip()
        evaluation.evaluated_at = datetime.now()
        evaluation.is_published = publish
        booking.status = "Completed"
        db.session.commit()

        if publish:
            flash(f"Result published: {evaluation.total:g}/{exam.max_score}", "success")
        else:
            flash("Draft saved (not visible to the student yet)", "info")
        return back

    current = {s.rubric_id: s.score for s in evaluation.scores} if evaluation else {}
    return render_template("examiner/evaluate.html", booking=booking, exam=exam,
                           rubrics=rubrics, current=current, evaluation=evaluation)
