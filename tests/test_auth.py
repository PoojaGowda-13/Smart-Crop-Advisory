from pathlib import Path
from unittest.mock import patch, MagicMock
import pytest

from app import create_app, DB
from app.models.entities import User, Disease


class AuthTestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str((Path(__file__).resolve().parent.parent / 'uploads').resolve())
    CROP_MODEL_DIR = str((Path(__file__).resolve().parent.parent / 'ml' / 'saved_models').resolve())
    LOW_CONFIDENCE_THRESHOLD = 0.60
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024
    GOOGLE_CLIENT_ID = ''
    GOOGLE_CLIENT_SECRET = ''
    GOOGLE_REDIRECT_URI = ''


@pytest.fixture()
def auth_app():
    app = create_app(AuthTestConfig)
    yield app


@pytest.fixture()
def auth_client(auth_app):
    return auth_app.test_client()


def test_login_page_has_signup_and_google_links(auth_client):
    resp = auth_client.get('/login')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert '/register' in html
    assert '/auth/google' in html


def test_signup_password_mismatch_stays_on_register(auth_client):
    resp = auth_client.post('/register', data={
        'name': 'Test User',
        'email': 'test@example.com',
        'password': 'password123',
        'confirm_password': 'different123',
    })
    assert resp.status_code == 200
    assert 'Passwords do not match' in resp.get_data(as_text=True)


def test_signup_success_redirects_to_login_and_login_works(auth_client, auth_app):
    resp = auth_client.post('/register', data={
        'name': 'Ananya Rao',
        'email': 'ananya@example.com',
        'password': 'password123',
        'confirm_password': 'password123',
    }, follow_redirects=False)
    assert resp.status_code == 302
    assert '/login' in resp.headers['Location']

    # Dashboard must still be protected after registration until login
    dash_unauth = auth_client.get('/dashboard', follow_redirects=False)
    assert dash_unauth.status_code == 302
    assert '/login' in dash_unauth.headers['Location']

    # Now log in
    login_resp = auth_client.post('/login', data={
        'email': 'ananya@example.com',
        'password': 'password123',
    }, follow_redirects=False)
    assert login_resp.status_code == 302
    assert '/dashboard' in login_resp.headers['Location']

    dash_auth = auth_client.get('/dashboard')
    assert dash_auth.status_code == 200
    assert 'Ananya Rao' in dash_auth.get_data(as_text=True)

    # Logout clears session
    auth_client.get('/logout')
    dash_after_logout = auth_client.get('/dashboard', follow_redirects=False)
    assert dash_after_logout.status_code == 302


def test_google_oauth_unconfigured_redirects_gracefully(auth_client):
    resp = auth_client.get('/auth/google', follow_redirects=True)
    assert resp.status_code == 200
    assert 'Google Sign-In is not configured' in resp.get_data(as_text=True)


def test_google_oauth_flow_creates_user_and_logs_in(auth_app, auth_client):
    auth_app.config['GOOGLE_CLIENT_ID'] = 'test-client-id'
    auth_app.config['GOOGLE_CLIENT_SECRET'] = 'test-client-secret'

    start = auth_client.get('/auth/google', follow_redirects=False)
    assert start.status_code == 302
    loc = start.headers['Location']
    assert 'accounts.google.com/o/oauth2/v2/auth' in loc

    with auth_client.session_transaction() as sess:
        state = sess['oauth_state']

    token_mock = MagicMock(ok=True)
    token_mock.json.return_value = {'access_token': 'fake-google-token'}
    info_mock = MagicMock(ok=True)
    info_mock.json.return_value = {
        'sub': 'google-sub-12345',
        'email': 'farmer.google@example.com',
        'name': 'Google Farmer',
    }

    with patch('app.routes.main.requests.post', return_value=token_mock), \
         patch('app.routes.main.requests.get', return_value=info_mock):
        cb = auth_client.get(f'/auth/google/callback?code=abc&state={state}', follow_redirects=False)

    assert cb.status_code == 302
    assert '/dashboard' in cb.headers['Location']

    with auth_app.app_context():
        user = DB.session.query(User).filter_by(email='farmer.google@example.com').first()
        assert user is not None
        assert user.google_id == 'google-sub-12345'
        assert user.auth_provider == 'google'


def test_disease_page_has_camera_controls(auth_client):
    resp = auth_client.get('/disease')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    assert 'camera-video' in html
    assert 'capture-btn' in html
    assert 'retake-btn' in html
    assert 'use-photo-btn' in html
