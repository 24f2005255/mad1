from flask import Blueprint, render_template
from Controllers.decorators import role_required

examiner_bp = Blueprint("examiner", __name__, url_prefix="/examiner")


@examiner_bp.route("/")
@role_required("examiner")
def dashboard():
    return render_template("examiner/dashboard.html")