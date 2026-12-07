from datetime import datetime
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import current_user
from sqlalchemy import update, or_
from model import db, Course, Exam, Slot, Booking, Evaluation
from Controllers.decorators import role_required

student_bp = Blueprint("student", __name__, url_prefix="/student")

EXAM_TYPES = ["Viva", "Practical", "Project Demo", "Assessment"]

def my_profile():
    return current_user.student_profile

def booking_open(exam):
    now = datetime.now()
    return exam.status == "Booking Open" and exam.booking_start <= now <= exam.booking_end

def my_active_booking(exam_id):
    """The student's non-cancelled booking for this exam, or None."""
    return Booking.query.filter(Booking.student_id == my_profile().id,
                                Booking.exam_id == exam_id,
                                Booking.status != "Cancelled").first()

def my_results_query():
    return (Evaluation.query.join(Booking)
            .filter(Booking.student_id == my_profile().id, Evaluation.is_published == True))

@student_bp.route("/")
@role_required("student")
def dashboard():
    profile = my_profile()
    now = datetime.now()

    open_exams = [e for e in Exam.query.filter_by(status="Booking Open").all() if booking_open(e)]
    upcoming = (Booking.query.join(Slot)
                .filter(Booking.student_id == profile.id, Booking.status == "Booked",
                        Slot.start_time >= now)
                .order_by(Slot.start_time).all())
    stats = {
        "Open for booking": len(open_exams),
        "Upcoming exams": len(upcoming),
        "Total bookings": Booking.query.filter_by(student_id=profile.id).count(),
        "Results published": my_results_query().count(),
    }
    return render_template("student/dashboard.html", stats=stats,
                           open_exams=open_exams, upcoming=upcoming)

@student_bp.route("/exams")
@role_required("student")
def exams():
    q = request.args.get("q", "").strip()
    exam_type = request.args.get("type", "")

    query = Exam.query.join(Course).filter(Exam.status != "Draft")
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Exam.name.ilike(like), Course.code.ilike(like), Course.name.ilike(like)))
    if exam_type in EXAM_TYPES:
        query = query.filter(Exam.exam_type == exam_type)

    all_exams = query.order_by(Exam.booking_start).all()
    booked_ids = {b.exam_id for b in my_profile().bookings if b.status != "Cancelled"}
    return render_template("student/exams.html", exams=all_exams, q=q, exam_type=exam_type,
                           types=EXAM_TYPES, booked_ids=booked_ids, booking_open=booking_open)

@student_bp.route("/exams/<int:exam_id>")
@role_required("student")
def exam_detail(exam_id):
    exam = db.get_or_404(Exam, exam_id)
    if exam.status == "Draft":
        abort(404)
    slots = (Slot.query.filter(Slot.exam_id == exam.id, Slot.status != "Cancelled")
             .order_by(Slot.start_time).all())
    return render_template("student/exam_detail.html", exam=exam, slots=slots,
                           is_open=booking_open(exam), my_booking=my_active_booking(exam.id))

@student_bp.route("/slots/<int:slot_id>/book", methods=["POST"])
@role_required("student")
def book_slot(slot_id):
    slot = db.get_or_404(Slot, slot_id)
    exam = slot.exam
    back = redirect(url_for("student.exam_detail", exam_id=exam.id))

    if not booking_open(exam):
        flash("Booking is not open for this exam", "danger")
        return back

    if slot.status == "Cancelled":
        flash("This slot has been cancelled", "danger")
        return back

    if my_active_booking(exam.id):
        flash("You already have a booking for this exam. Cancel it first to change slots.", "warning")
        return back

    result = db.session.execute(
        update(Slot)
        .where(Slot.id == slot.id, Slot.available_seats > 0)
        .values(available_seats=Slot.available_seats - 1)
    )
    if result.rowcount == 0:
        db.session.rollback()
        flash("Sorry, this slot is full", "danger")
        return back

    db.session.add(Booking(student_id=my_profile().id, slot_id=slot.id, exam_id=exam.id))
    db.session.refresh(slot)
    if slot.available_seats == 0:
        slot.status = "Full"
    db.session.commit()

    flash(f"Booked: {exam.name} on {slot.start_time.strftime('%d %b, %H:%M')}", "success")
    return redirect(url_for("student.bookings"))

@student_bp.route("/bookings/<int:booking_id>/cancel", methods=["POST"])
@role_required("student")
def cancel_booking(booking_id):
    booking = db.get_or_404(Booking, booking_id)

    if booking.student_id != my_profile().id:
        abort(403)
    if booking.status != "Booked":
        flash("Only active bookings can be cancelled", "warning")
        return redirect(url_for("student.bookings"))
    if datetime.now() > booking.exam.booking_end:
        flash("The booking deadline has passed. Contact admin to reschedule.", "danger")
        return redirect(url_for("student.bookings"))

    booking.status = "Cancelled"
    slot = booking.slot
    slot.available_seats += 1
    if slot.status == "Full":
        slot.status = "Available"
    db.session.commit()

    flash("Booking cancelled", "info")
    return redirect(url_for("student.bookings"))

@student_bp.route("/bookings")
@role_required("student")
def bookings():
    history = (Booking.query.filter_by(student_id=my_profile().id)
               .order_by(Booking.booked_at.desc()).all())
    return render_template("student/bookings.html", bookings=history, now=datetime.now())

@student_bp.route("/results")
@role_required("student")
def results():
    evaluations = my_results_query().order_by(Evaluation.evaluated_at.desc()).all()
    return render_template("student/results.html", evaluations=evaluations)

@student_bp.route("/profile", methods=["GET", "POST"])
@role_required("student")
def profile():
    profile = my_profile()

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        department = request.form.get("department", "").strip()
        new_password = request.form.get("new_password", "")

        if not name or not department:
            flash("Name and department are required", "danger")
            return redirect(url_for("student.profile"))
        if new_password and len(new_password) < 6:
            flash("New password must be at least 6 characters", "danger")
            return redirect(url_for("student.profile"))

        current_user.name = name
        profile.department = department
        if new_password:
            current_user.set_password(new_password)
        db.session.commit()
        flash("Profile updated", "success")
        return redirect(url_for("student.profile"))

    return render_template("student/profile.html", profile=profile)
