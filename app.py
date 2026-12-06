from flask import Flask, url_for
from flask_login import LoginManager, current_user
from flask import redirect, render_template
from model import User, db 
from flask import render_template
from Controllers.auth import auth_bp
from Controllers.admin import admin_bp
from Controllers.examiner import examiner_bp
from Controllers.student import student_bp

app = Flask(__name__)


app.config["SECRET_KEY"] = "chickenwings"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///emp.db"
db.init_app(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login" 

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

app.register_blueprint(auth_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(examiner_bp)
app.register_blueprint(student_bp)

login_manager.login_view = "auth.login"

def seed_admin():
    existing = User.query.filter_by(role = "admin").first()
    if existing is None:
        admin = User(name="admin",username = 'useradmin', email='admin123@gmail.com', role="admin",is_approved=True)
        admin.set_password("Admin123")
        db.session.add(admin)
        db.session.commit()
        print("user created successfully.")

#app.register_blueprint(auth_bp)  

with app.app_context():
    db.create_all()
    seed_admin()

@app.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for(current_user.role + ".dashboard"))
    return render_template("home.html")

if __name__ == "__main__":
    app.run(debug=True)




