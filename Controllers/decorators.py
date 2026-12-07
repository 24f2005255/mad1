from functools import wraps
from flask import redirect, render_template, url_for, flash
from flask_login import current_user, logout_user

def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):

            if not current_user.is_authenticated:
                flash("Please log in first", "warning")
                return redirect(url_for("auth.login"))

            if not current_user.is_active:
                logout_user()
                flash("Your account has been deactivated. Contact admin.", "warning")
                return redirect(url_for("auth.login"))

            if current_user.role != role:
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for("home"))

            if role == "examiner" and current_user.examiner_profile is None:
                logout_user()
                flash("Your examiner profile is incomplete. Please register again.", "danger")
                return redirect(url_for("auth.login"))
            if role == "student" and current_user.student_profile is None:
                logout_user()
                flash("Your student profile is incomplete. Please register again.", "danger")
                return redirect(url_for("auth.login"))

            if role == "examiner" and not current_user.is_approved:
                return render_template("examiner/pending.html")

            return f(*args, **kwargs)
        return wrapper
    return decorator
