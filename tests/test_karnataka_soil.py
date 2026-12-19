import csv
from pathlib import Path
from unittest.mock import patch

import pytest

from app import create_app
from app.services import karnataka_soil


SAMPLE_ROWS = [
    {
        'fiscal_year': '2017-19',
        'state': 'Karnataka',
        'district_as_per_source': 'Tumakuru',
        'district_as_per_lgd': 'Tumakuru',
        'district_lgd_code': '571',
        'village': 'Kyathasandra',
        'point_id': '1',
        'latitude': '13.3100',
        'longitude': '77.1500',
        'nitrogen_kg_per_hectare': '110.0',
        'phosphorous_kg_per_hectare': '35.0',
        'potassium_kg_per_hectare': '140.0',
        'ph': '6.8',
    },
    {
        'fiscal_year': '2024-25',
        'state': 'Karnataka',
        'district_as_per_source': 'Tumakuru',
        'district_as_per_lgd': 'Tumakuru',
        'district_lgd_code': '571',
        'village': 'Kyathasandra',
        'point_id': '2',
        'latitude': '13.3110',
        'longitude': '77.1510',
        'nitrogen_kg_per_hectare': '95.0',
        'phosphorous_kg_per_hectare': '42.0',
        'potassium_kg_per_hectare': '120.0',
        'ph': '6.5',
    },
    {
        'fiscal_year': '2024-25',
        'state': 'Karnataka',
        'district_as_per_source': 'Mysuru',
        'district_as_per_lgd': 'Mysuru',
        'district_lgd_code': '577',
        'village': 'Hinkal',
        'point_id': '3',
        'latitude': '12.3100',
        'longitude': '76.6100',
        'nitrogen_kg_per_hectare': '88.0',
        'phosphorous_kg_per_hectare': '39.0',
        'potassium_kg_per_hectare': '115.0',
        'ph': '6.4',
    },
]


@pytest.fixture()
def temp_soil_csv(tmp_path, monkeypatch):
    csv_path = tmp_path / 'karnataka_soil_health.csv'
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=list(SAMPLE_ROWS[0].keys()))
        writer.writeheader()
        writer.writerows(SAMPLE_ROWS)
    monkeypatch.setenv('KARNATAKA_SOIL_DATASET_PATH', str(csv_path))
    karnataka_soil._CACHE.update({'path': None, 'mtime': None, 'df': None})
    return csv_path


class SoilTestConfig:
    TESTING = True
    SECRET_KEY = 'test-secret'
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = str((Path(__file__).resolve().parent.parent / 'uploads').resolve())
    CROP_MODEL_DIR = str((Path(__file__).resolve().parent.parent / 'ml' / 'saved_models').resolve())
    LOW_CONFIDENCE_THRESHOLD = 0.60
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024


def test_tumakuru_same_village_and_latest_survey_preferred(temp_soil_csv):
    res = karnataka_soil.lookup_karnataka_soil(13.3105, 77.1505, district='Tumakuru', village='Kyathasandra')
    assert res['available'] is True
    assert res['status'] == 'verified_nearby'
    assert res['village'] == 'Kyathasandra'
    assert res['survey_year'] == '2024-25'
    assert res['distance_km'] < 1.0
    assert res['N'] == pytest.approx(102.5, abs=0.1)


def test_mysuru_regional_estimate_when_farther_than_5km(temp_soil_csv):
    res = karnataka_soil.lookup_karnataka_soil(12.2200, 76.6500, district='Mysuru')
    assert res['available'] is True
    assert res['status'] == 'regional_estimate'
    assert res['district'] == 'Mysuru'
    assert res['N'] == 88.0
    assert res['ph'] == 6.4


def test_no_nearby_records_returns_unavailable_never_invents(temp_soil_csv):
    res = karnataka_soil.lookup_karnataka_soil(15.3647, 75.1240, district='Dharwad')
    assert res['available'] is False
    assert res['status'] == 'unavailable'
    assert res['N'] is None and res['P'] is None and res['K'] is None and res['ph'] is None


def test_soil_refresh_api_and_crop_ui(temp_soil_csv):
    app = create_app(SoilTestConfig)
    client = app.test_client()

    html = client.get('/crop').get_data(as_text=True)
    assert 'refresh-soil-btn' in html
    assert 'soil-health-status' in html

    with patch('app.routes.api.fetch_soilgrids_data', return_value={'available': False, 'status': 'unavailable'}):
        resp = client.post('/api/soil/refresh', json={'lat': 13.3105, 'lon': 77.1505, 'district': 'Tumakuru', 'village': 'Kyathasandra'})
    assert resp.status_code == 200
    k_soil = resp.get_json()['data']['karnataka_soil']
    assert k_soil['available'] is True
    assert k_soil['status'] == 'verified_nearby'


def test_uploaded_karnataka_csv_district_and_village_lookup(monkeypatch):
    monkeypatch.delenv('KARNATAKA_SOIL_DATASET_PATH', raising=False)
    karnataka_soil._CACHE.update({'path': None, 'mtime': None, 'df': None})

    # Village match in Raichur
    res_raichur = karnataka_soil.lookup_karnataka_soil(16.2076, 77.3463, district='Raichur District', village='Ganadal')
    assert res_raichur['available'] is True
    assert res_raichur['status'] == 'verified_nearby'
    assert res_raichur['survey_year'] == '2026'
    assert res_raichur['N'] > 0 and res_raichur['P'] > 0 and res_raichur['K'] > 0 and res_raichur['ph'] > 0

    # District match in Chikkaballapura
    res_cb = karnataka_soil.lookup_karnataka_soil(13.4355, 77.7315, district='Chikkaballapura')
    assert res_cb['available'] is True
    assert res_cb['status'] == 'regional_estimate'
    assert res_cb['survey_year'] == '2026'

    # Uncovered district returns unavailable (no fake data)
    res_tmk = karnataka_soil.lookup_karnataka_soil(13.3392, 77.1140, district='Tumakuru')
    assert res_tmk['available'] is False
    assert res_tmk['status'] == 'unavailable'
