import io
import json
from pathlib import Path

import pytest

from app import create_app, DB
from app.models.entities import User, Crop, Disease, DiseasePrediction


class TestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = '/tmp'
    CROP_MODEL_DIR = str(Path(__file__).resolve().parent.parent / 'ml' / 'saved_models')
    LOW_CONFIDENCE_THRESHOLD = 0.60
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


@pytest.fixture()
def app():
    app = create_app(TestConfig)
    with app.app_context():
        DB.session.add(Crop(name='rice', name_kn='ಅಕ್ಕಿ', season_en='Kharif', season_kn='ಖರೀಫ್', soil_en='Loam', soil_kn='ಲೋಮ್', water_en='High', water_kn='ಹೆಚ್ಚು'))
        DB.session.commit()
    yield app


@pytest.fixture()
def client(app):
    return app.test_client()


def test_crop_missing_fields(client):
    response = client.post('/api/crop/predict', json={'lang':'en'})
    assert response.status_code == 422
    assert response.get_json()['status'] == 'error'


def test_disease_missing_file(client):
    response = client.post('/api/disease/predict', data={'lang':'en'})
    assert response.status_code == 422


def test_disease_rejects_non_image(client):
    response = client.post('/api/disease/predict', data={'lang':'en','image':(io.BytesIO(b'not-an-image'),'leaf.txt')}, content_type='multipart/form-data')
    assert response.status_code == 422


def test_history_empty(client):
    response = client.get('/api/history?type=crop')
    assert response.status_code == 200
    assert response.get_json()['data']['total'] == 0


def test_dashboard_empty(client):
    response = client.get('/api/dashboard/stats')
    assert response.status_code == 200
    data = response.get_json()['data']
    assert data['total_crop_predictions'] == 0
    assert data['total_disease_detections'] == 0


def test_dashboard_counts_healthy_disease_classes(client, app):
    with app.app_context():
        DB.session.add(DiseasePrediction(
            image_path='uploads/test.jpg',
            result='Tomato___healthy',
            confidence=0.98,
            top3_json=[],
        ))
        DB.session.commit()

    response = client.get('/api/dashboard/stats')
    assert response.status_code == 200
    assert response.get_json()['data']['healthy_vs_diseased'] == {
        'healthy': 1,
        'diseased': 0,
    }


def test_disease_library_seed_json():
    path = Path(__file__).resolve().parent.parent / 'database' / 'seed_diseases.json'
    classes = json.loads(path.read_text(encoding='utf-8'))
    assert len(classes) == 38


def test_i18n_keys_match():
    base = Path(__file__).resolve().parent.parent / 'app' / 'static' / 'i18n'
    en = json.loads((base/'en.json').read_text(encoding='utf-8'))
    kn = json.loads((base/'kn.json').read_text(encoding='utf-8'))
    assert set(en) == set(kn)


def test_crop_real_model_prediction(client):
    response = client.post('/api/crop/predict', json={'N':90,'P':40,'K':40,'temperature':20,'humidity':80,'ph':6.5,'rainfall':200,'lang':'en'})
    assert response.status_code == 200
    data = response.get_json()['data']
    assert len(data['top3']) == 3
    assert all(0 <= item['confidence'] <= 100 for item in data['top3'])
