import io
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from PIL import Image

from app import create_app, DB
from app.models.entities import Crop


class CropUpgradeConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str((Path(__file__).resolve().parent.parent / 'uploads').resolve())
    CROP_MODEL_DIR = str((Path(__file__).resolve().parent.parent / 'ml' / 'saved_models').resolve())
    LOW_CONFIDENCE_THRESHOLD = 0.60
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


@pytest.fixture()
def upgrade_client():
    app = create_app(CropUpgradeConfig)
    with app.app_context():
        DB.session.add(Crop(
            name='rice', name_kn='ಅಕ್ಕಿ',
            season_en='Kharif', season_kn='ಖರೀಫ್',
            soil_en='Clayey loam', soil_kn='ಜೇಡಿ ದೋಮಟ್',
            water_en='High', water_kn='ಹೆಚ್ಚು',
        ))
        DB.session.commit()
    return app.test_client()


def test_crop_page_has_upgraded_controls(upgrade_client):
    resp = upgrade_client.get('/crop')
    html = resp.get_data(as_text=True)
    assert resp.status_code == 200
    for elem_id in (
        'detect-location-btn',
        'manual-location-input',
        'soil-camera-btn',
        'soil-file-input',
        'soil-report-input',
        'crop-form',
    ):
        assert elem_id in html


def test_location_detect_mocked_services(upgrade_client):
    with patch('app.routes.api.reverse_geocode', return_value={
        'available': True, 'latitude': 12.2958, 'longitude': 76.6394,
        'district': 'Mysuru', 'state': 'Karnataka', 'country': 'India',
        'source': 'OpenStreetMap Nominatim', 'status': 'measured',
    }), patch('app.routes.api.fetch_open_meteo_weather', return_value={
        'available': True, 'temperature': 26.5, 'humidity': 72.0, 'rainfall': 84.2,
        'source': 'Open-Meteo', 'status': 'measured',
    }), patch('app.routes.api.fetch_soilgrids_data', return_value={
        'available': True, 'ph_estimate': 6.4, 'texture_class': 'Clay Loam',
        'source': 'ISRIC SoilGrids v2.0 (0-5 cm)', 'status': 'estimated',
    }):
        resp = upgrade_client.post('/api/location/detect', json={'lat': 12.2958, 'lon': 76.6394, 'lang': 'en'})
    assert resp.status_code == 200
    data = resp.get_json()['data']
    assert data['location']['district'] == 'Mysuru'
    assert data['weather']['temperature'] == 26.5
    assert data['soil']['status'] == 'estimated'


def test_soil_analyze_image_returns_characteristics_and_limitations(upgrade_client):
    img = Image.new('RGB', (120, 120), color=(140, 60, 40))
    buf = io.BytesIO()
    img.save(buf, format='JPEG')
    buf.seek(0)

    resp = upgrade_client.post(
        '/api/soil/analyze-image',
        data={'image': (buf, 'red_soil.jpg'), 'lang': 'en'},
        content_type='multipart/form-data',
    )
    assert resp.status_code == 200
    data = resp.get_json()['data']
    assert 'Red' in data['soil_color']
    assert 'CANNOT accurately measure' in data['limitations']
    assert len(data['characteristics']) >= 1


def test_soil_parse_report_txt_and_csv(upgrade_client):
    txt = b'Soil Lab Report\nNitrogen (N): 88 kg/ha\nPhosphorus (P): 42 kg/ha\nPotassium (K): 45\npH: 6.4\n'
    resp = upgrade_client.post(
        '/api/soil/parse-report',
        data={'report': (io.BytesIO(txt), 'lab_report.txt')},
        content_type='multipart/form-data',
    )
    assert resp.status_code == 200
    data = resp.get_json()['data']
    assert data['extracted'] == {'N': 88.0, 'P': 42.0, 'K': 45.0, 'ph': 6.4}
    assert data['missing'] == []

    csv_data = b'N,P,ph\n75,38,6.7\n'
    resp2 = upgrade_client.post(
        '/api/soil/parse-report',
        data={'report': (io.BytesIO(csv_data), 'lab_report.csv')},
        content_type='multipart/form-data',
    )
    assert resp2.status_code == 200
    data2 = resp2.get_json()['data']
    assert data2['extracted'] == {'N': 75.0, 'P': 38.0, 'ph': 6.7}
    assert data2['missing'] == ['K']


def test_crop_predict_enriched_reasons_and_guidance(upgrade_client):
    resp = upgrade_client.post('/api/crop/predict', json={
        'N': 90, 'P': 42, 'K': 43,
        'temperature': 21, 'humidity': 82, 'ph': 6.5, 'rainfall': 200,
        'lang': 'en',
    })
    assert resp.status_code == 200
    top3 = resp.get_json()['data']['top3']
    assert len(top3) == 3
    assert top3[0]['crop'] == 'rice'
    assert len(top3[0]['reasons']) == 3
    assert top3[0]['guidance']['season'] == 'Kharif'
