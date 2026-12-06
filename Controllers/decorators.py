from functools import wraps
from flask import redirect, render_template, url_for, flash
from flask_login import current_user

def role_required(role):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                flash("Please lopg in first", "warning")
                return redirect(url_for("auth.login"))
            if current_user.role != role:
                flash("You do not have permission to access this page.", "danger")
                return redirect(url_for("home"))
            if role == "examiner" and not current_user.is_approved:
                return render_template("examiner/pending.html")
            return f(*args, **kwargs)   # all checks passed → run the actual route
        return wrapper
    return decorator
