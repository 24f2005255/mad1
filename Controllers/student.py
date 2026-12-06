from flask import Blueprint, render_template
from Controllers.decorators import role_required

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/")
@role_required("student")
def dashboard():
    return render_template("student/dashboard.html")