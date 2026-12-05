import os
from datetime import datetime

import pandas as pd
from flask import send_from_directory

from analysis.pipeline import BASE_DIR, DATA_CLEAN, PipelineError
from analysis.visuals import generate_all
from dotenv import load_dotenv
from flask import Flask, render_template, redirect, url_for, flash
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from flask_wtf.csrf import CSRFProtect, CSRFError
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash

from forms import RegisterForm, LoginForm
from models import db, User

load_dotenv()

app = Flask(__name__, instance_relative_config=True)
os.makedirs(app.instance_path, exist_ok=True)

app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(app.instance_path, 'app.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
csrf = CSRFProtect(app)

login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please sign in to continue.'
login_manager.login_message_category = 'error'
OUTPUT_DIR = BASE_DIR / 'outputs'
TABLE_NAMES = ['descriptive_stats', 'correlation', 'group_comparison',
               'cleaning_summary', 'band_summary']


def load_results():
    tables = {}
    for name in TABLE_NAMES:
        path = OUTPUT_DIR / 'tables' / f'{name}.csv'
        if not path.exists():
            return None
        tables[name] = pd.read_csv(path)
    return tables

@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (TypeError, ValueError):
        return None


@app.route('/')
def home():
    return render_template('home.html')


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    return render_template('contact.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User(email=email, password=generate_password_hash(form.password.data))
        try:
            db.session.add(user)
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash('This email is already registered.', 'error')
            return render_template('register.html', form=form)
        flash('Account created. Please sign in.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    form = LoginForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password, form.password.data):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid email or password.', 'error')
    return render_template('login.html', form=form)


@app.route('/logout', methods=['POST'])
@login_required
def logout():
    logout_user()
    return redirect(url_for('signed_out'))


@app.route('/signed-out')
def signed_out():
    return render_template('signed_out.html')


@app.route('/dashboard')
@login_required
def dashboard():
    tables = load_results()
    if tables is None:
        return render_template('dashboard.html', ready=False)
    cleaning = dict(zip(tables['cleaning_summary']['step'], tables['cleaning_summary']['value']))
    near, far = tables['group_comparison'].iloc[0], tables['group_comparison'].iloc[1]
    corr = tables['correlation'].iloc[0]
    html = {n: t.round(4).to_html(index=False, classes='data', border=0) for n, t in tables.items()}
    preview = ''
    if DATA_CLEAN.exists():
        preview = pd.read_csv(DATA_CLEAN, nrows=10).round(3).to_html(index=False, classes='data', border=0)
    stamp = (OUTPUT_DIR / 'tables' / 'descriptive_stats.csv').stat().st_mtime
    return render_template('dashboard.html', ready=True, html=html, cleaning=cleaning,
                           near=near, far=far, corr=corr, preview=preview,
                           updated=datetime.fromtimestamp(stamp).strftime('%Y-%m-%d %H:%M'))

@app.route('/outputs/<path:filename>')
@login_required
def output_file(filename):
    return send_from_directory(OUTPUT_DIR, filename)


@app.errorhandler(404)
def page_not_found(e):
    return render_template('404.html'), 404


@app.errorhandler(CSRFError)
def csrf_error(e):
    flash('Your session expired. Please try again.', 'error')
    return redirect(url_for('login'))

@app.route('/run-analysis', methods=['POST'])
@login_required
def run_analysis():
    try:
        seconds = generate_all()
    except PipelineError as err:
        flash(f'Analysis could not run: {err}', 'error')
    except Exception:
        app.logger.exception('Analysis failed')
        flash('Unexpected error while running the analysis. Check the server log.', 'error')
    else:
        flash(f'Analysis finished in {seconds:.1f} s.', 'success')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)