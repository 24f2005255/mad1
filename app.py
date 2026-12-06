from flask import Flask
from flask_login import LoginManager
from model import db, User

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

def seed_admin():
    existing = User.query.filter_by(role = "admin").first()
    if existing is None:
        admin = User(name="admin",username = 'useradmin', email='admin123@gmail.com', role="admin",is_approved=True)
        admin.set_password("Admin123")
        db.session.add(admin)
        db.session.commit()
        print("user created successfully.")

with app.app_context():
    db.create_all()
    seed_admin()

@app.route("/")
def home():
    return "Exam Managment is running"

if __name__ == "__main__":
    app.run(debug=True)



