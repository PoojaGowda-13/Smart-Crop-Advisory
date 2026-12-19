import re
import secrets
from functools import wraps
from urllib.parse import urlencode
import requests
from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from app import DB, csrf
from app.models.entities import User

main_bp = Blueprint('main', __name__)
EMAIL_RE = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get('user'):
            flash('Please log in to access the dashboard.', 'error')
            return redirect(url_for('main.login', next=request.path))
        return view(*args, **kwargs)
    return wrapped


def _safe_next_url(target):
    if target and target.startswith('/') and not target.startswith('//'):
        return target
    return url_for('main.dashboard')


def response_lang():
    return request.args.get('lang', session.get('lang', 'en'))


@main_bp.app_context_processor
def inject_globals():
    lang = session.get('lang', 'en')
    return {'lang': lang, 'current_user': session.get('user')}


@main_bp.route('/')
def home():
    return render_template('home.html')


@main_bp.route('/crop')
def crop_page():
    return render_template('crop.html')


@main_bp.route('/disease')
def disease_page():
    return render_template('disease.html')


@main_bp.route('/diseases')
def diseases_page():
    return render_template('disease_library.html')


@main_bp.route('/diseases/<int:disease_id>')
def disease_detail(disease_id):
    return render_template('disease_detail.html', disease_id=disease_id)


@main_bp.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')


@main_bp.route('/history')
def history():
    return render_template('history.html')


@main_bp.route('/about')
def about():
    return render_template('about.html')


@main_bp.route('/login', methods=['GET','POST'])
def login():
    if session.get('user'):
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        email = request.form.get('email','').strip().lower()
        password = request.form.get('password','')
        user = DB.session.query(User).filter_by(email=email).first()
        if user and user.check_password(password):
            session['user'] = {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'auth_provider': getattr(user, 'auth_provider', 'local'),
            }
            return redirect(_safe_next_url(request.args.get('next') or request.form.get('next')))
        flash('Invalid email or password', 'error')
    return render_template('login.html', next_url=request.args.get('next', ''))


@main_bp.route('/register', methods=['GET','POST'])
def register():
    if session.get('user'):
        return redirect(url_for('main.dashboard'))
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        email = request.form.get('email','').strip().lower()
        password = request.form.get('password','')
        confirm_password = request.form.get('confirm_password','')
        if len(name) < 2:
            flash('Full name must be at least 2 characters.', 'error')
        elif not EMAIL_RE.match(email):
            flash('Please enter a valid email address.', 'error')
        elif len(password) < 8:
            flash('Password must be at least 8 characters.', 'error')
        elif password != confirm_password:
            flash('Passwords do not match.', 'error')
        elif DB.session.query(User).filter_by(email=email).first():
            flash('An account already exists for this email.', 'error')
        else:
            user = User(name=name, email=email, auth_provider='local')
            user.set_password(password)
            DB.session.add(user)
            DB.session.commit()
            flash('Account created successfully. Please log in.', 'success')
            return redirect(url_for('main.login'))
        return render_template('register.html', form_name=name, form_email=email)
    return render_template('register.html', form_name='', form_email='')


@main_bp.route('/auth/google')
def google_login():
    client_id = current_app.config.get('GOOGLE_CLIENT_ID', '').strip()
    client_secret = current_app.config.get('GOOGLE_CLIENT_SECRET', '').strip()
    if not client_id or not client_secret:
        flash('Google Sign-In is not configured. Add GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET to .env.', 'error')
        return redirect(url_for('main.login'))
    state = secrets.token_urlsafe(24)
    session['oauth_state'] = state
    redirect_uri = current_app.config.get('GOOGLE_REDIRECT_URI') or url_for('main.google_callback', _external=True)
    params = urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'state': state,
        'access_type': 'online',
        'prompt': 'select_account',
    })
    return redirect(f'https://accounts.google.com/o/oauth2/v2/auth?{params}')


@main_bp.route('/auth/google/callback')
def google_callback():
    if request.args.get('error'):
        flash('Google Sign-In was cancelled or denied.', 'error')
        return redirect(url_for('main.login'))
    expected_state = session.pop('oauth_state', None)
    if not expected_state or request.args.get('state') != expected_state:
        flash('Invalid OAuth state. Please try signing in again.', 'error')
        return redirect(url_for('main.login'))
    code = request.args.get('code')
    if not code:
        flash('Missing Google authorization code.', 'error')
        return redirect(url_for('main.login'))

    client_id = current_app.config.get('GOOGLE_CLIENT_ID', '').strip()
    client_secret = current_app.config.get('GOOGLE_CLIENT_SECRET', '').strip()
    redirect_uri = current_app.config.get('GOOGLE_REDIRECT_URI') or url_for('main.google_callback', _external=True)

    try:
        token_resp = requests.post(
            'https://oauth2.googleapis.com/token',
            data={
                'code': code,
                'client_id': client_id,
                'client_secret': client_secret,
                'redirect_uri': redirect_uri,
                'grant_type': 'authorization_code',
            },
            timeout=10,
        )
        token_data = token_resp.json()
        access_token = token_data.get('access_token')
        if not token_resp.ok or not access_token:
            flash('Could not complete Google authentication.', 'error')
            return redirect(url_for('main.login'))

        info_resp = requests.get(
            'https://www.googleapis.com/oauth2/v3/userinfo',
            headers={'Authorization': f'Bearer {access_token}'},
            timeout=10,
        )
        profile = info_resp.json()
    except requests.RequestException:
        flash('Network error while contacting Google. Please try again.', 'error')
        return redirect(url_for('main.login'))

    email = (profile.get('email') or '').strip().lower()
    sub = (profile.get('sub') or '').strip()
    name = (profile.get('name') or email.split('@')[0] or 'Google User').strip()[:100]
    if not email or not sub:
        flash('Google account did not provide an email address.', 'error')
        return redirect(url_for('main.login'))

    user = DB.session.query(User).filter((User.google_id == sub) | (User.email == email)).first()
    if user is None:
        user = User(name=name, email=email, google_id=sub, auth_provider='google')
        user.set_password(secrets.token_urlsafe(32))
        DB.session.add(user)
    else:
        if not user.google_id:
            user.google_id = sub
        if not user.name:
            user.name = name
    DB.session.commit()

    session['user'] = {'id': user.id, 'name': user.name, 'email': user.email, 'auth_provider': user.auth_provider}
    flash('Signed in with Google.', 'success')
    return redirect(url_for('main.dashboard'))


@main_bp.route('/logout')
def logout():
    session.pop('user', None)
    flash('You have been logged out.', 'success')
    return redirect(url_for('main.home'))


@main_bp.route('/set-language/<lang>', methods=['POST'])
@csrf.exempt
def set_language(lang):
    if lang not in ('en','kn'):
        lang = 'en'
    session['lang'] = lang
    return redirect(request.referrer or url_for('main.home'))
