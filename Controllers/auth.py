from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from model import db, User, StudentProfile, ExaminerProfile
from model import db, Course, Exam, User, Slot, Booking

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","").strip()
        if not email or not password:
            flash("Email and password are required", "danger")
            return redirect(url_for("auth.login"))
        user = User.query.filter_by(email=email).first()

        if  not user or not user.check_password(password):
            flash("Invalid email or password", "danger")
            return redirect(url_for("auth.login"))

        if not user.is_active:
            flash("Your account has been deactivated. Contact admin.", "warning")
            return redirect(url_for("auth.login"))

        login_user(user)
        flash(f"Welcome, {user.name}", "success")
        return redirect(url_for(user.role + ".dashboard"))
        pass
    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        role = request.form.get("role", "").strip()
        department = request.form.get("department", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        phone_number = request.form.get("phone_number", "").strip()

        if role not in ["student", "examiner"]:
            flash("Invalid role selected", "danger")
            return redirect(url_for("auth.register"))

        if not name or not username or not email or not password or not department:
            flash("All fields are required", "danger")
            return redirect(url_for("auth.register"))

        if role == "student" and not roll_number:
            flash("Roll number is required for students", "danger")
            return redirect(url_for("auth.register"))

        existing_user = User.query.filter((User.username == username) | (User.email == email)).first()
        if existing_user:
            flash("Username or email already exists", "danger")
            return redirect(url_for("auth.register"))

        if role == "student" and StudentProfile.query.filter_by(roll_number=roll_number).first():
            flash("Roll number already registered", "danger")
            return redirect(url_for("auth.register"))

        u = User(name=name, username=username, email=email, role=role,
                 is_approved=(role == "student"))
        u.set_password(password)

        db.session.add(u)
        db.session.flush()

        if role == "student":
            db.session.add(StudentProfile(user_id=u.id, roll_number=roll_number, department=department))
        else:
            db.session.add(ExaminerProfile(user_id=u.id, department=department, phone_number=phone_number))

        db.session.commit()

        if role == "examiner":
            flash("Registered! Your account is awaiting admin approval.", "info")
        else:
            flash("Registered! Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Logged out", "info")
    return redirect(url_for("auth.login"))