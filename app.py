import os
from flask import Flask, render_template, redirect, url_for, request, flash, Response, send_from_directory
from models import db, User
from forms import RegistrationForm, LoginForm, UploadVideoForm
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_admin import Admin, AdminIndexView, expose
from flask_admin.contrib.sqla import ModelView
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'replace-this-with-a-secure-key'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///site.db'
app.config['UPLOAD_FOLDER'] = 'videos'
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # Max 500MB videos

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# Create upload directory if not exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Admin views with role-based access
class MyAdminIndexView(AdminIndexView):
    @expose('/')
    @login_required
    def index(self):
        if current_user.role != 'admin':
            flash("Admins only!", "danger")
            return redirect(url_for('index'))
        return super(MyAdminIndexView, self).index()

class SecureModelView(ModelView):
    def is_accessible(self):
        return current_user.is_authenticated and current_user.role == 'admin'

admin = Admin(app, index_view=MyAdminIndexView())
admin.add_view(SecureModelView(User, db.session))

@app.before_request
def create_tables():
    db.create_all()
    # Create an admin user if none exists
    if not User.query.filter_by(username='admin').first():
        admin_user = User(username='admin', email='admin@example.com', role='admin')
        admin_user.set_password('adminpass')
        db.session.add(admin_user)
        db.session.commit()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        existing_user = User.query.filter((User.username == form.username.data) | (User.email == form.email.data)).first()
        if existing_user:
            flash("User with that username or email already exists.", "warning")
            return redirect(url_for('register'))
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash("Account created! You can now log in.", "success")
        return redirect(url_for('login'))
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            flash("Logged in successfully.", "success")
            return redirect(url_for('index'))
        else:
            flash("Login failed. Check username and password.", "danger")
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/video')
@login_required
def video():
    videos = os.listdir(app.config['UPLOAD_FOLDER'])
    return render_template('video.html', videos=videos)

@app.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    form = UploadVideoForm()
    if form.validate_on_submit():
        file = form.video.data
        filename = secure_filename(file.filename)
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        flash(f'Uploaded video: {filename}', 'success')
        return redirect(url_for('video'))
    return render_template('upload.html', form=form)

@app.route('/videos/<filename>')
@login_required
def stream_video(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True)
