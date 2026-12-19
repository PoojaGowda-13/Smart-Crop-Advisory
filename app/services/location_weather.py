import os
import requests

NOMINATIM_BASE = os.getenv('NOMINATIM_URL', 'https://nominatim.openstreetmap.org')
OPEN_METEO_URL = os.getenv('OPEN_METEO_URL', 'https://api.open-meteo.com/v1/forecast')
SOILGRIDS_URL = os.getenv('SOILGRIDS_URL', 'https://rest.isric.org/soilgrids/v2.0/properties/query')
USER_AGENT = 'SmartCropAI/1.0 (Academic Plant & Crop Advisory)'


def reverse_geocode(lat, lon):
    """Identify district and state from latitude/longitude via OpenStreetMap Nominatim."""
    try:
        resp = requests.get(
            f'{NOMINATIM_BASE}/reverse',
            params={'format': 'jsonv2', 'lat': lat, 'lon': lon, 'zoom': 10, 'addressdetails': 1},
            headers={'User-Agent': USER_AGENT},
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        addr = data.get('address') or {}
        district = (
            addr.get('state_district')
            or addr.get('county')
            or addr.get('city')
            or addr.get('town')
            or addr.get('village')
            or ''
        )
        village = addr.get('village') or addr.get('suburb') or addr.get('town') or ''
        state = addr.get('state') or addr.get('region') or ''
        country = addr.get('country') or ''
        return {
            'available': True,
            'latitude': round(float(lat), 5),
            'longitude': round(float(lon), 5),
            'village': village,
            'district': district,
            'state': state,
            'country': country,
            'display_name': data.get('display_name', ''),
            'source': 'OpenStreetMap Nominatim',
            'status': 'measured',
        }
    except (requests.RequestException, ValueError) as exc:
        return {
            'available': False,
            'latitude': round(float(lat), 5),
            'longitude': round(float(lon), 5),
            'district': '',
            'state': '',
            'country': '',
            'display_name': '',
            'source': 'OpenStreetMap Nominatim',
            'status': 'unavailable',
            'error': str(exc),
        }


def geocode_place(query):
    """Resolve a manual district/state text query to coordinates via Nominatim."""
    try:
        resp = requests.get(
            f'{NOMINATIM_BASE}/search',
            params={'format': 'jsonv2', 'q': query, 'limit': 1, 'addressdetails': 1},
            headers={'User-Agent': USER_AGENT},
            timeout=8,
        )
        resp.raise_for_status()
        results = resp.json()
        if not results:
            return {'available': False, 'error': 'Location not found. Try including district and state.'}
        item = results[0]
        lat = float(item['lat'])
        lon = float(item['lon'])
        addr = item.get('address') or {}
        district = (
            addr.get('state_district')
            or addr.get('county')
            or addr.get('city')
            or addr.get('town')
            or ''
        )
        village = addr.get('village') or addr.get('suburb') or addr.get('town') or ''
        state = addr.get('state') or addr.get('region') or ''
        return {
            'available': True,
            'latitude': round(lat, 5),
            'longitude': round(lon, 5),
            'village': village,
            'district': district,
            'state': state,
            'country': addr.get('country', ''),
            'display_name': item.get('display_name', query),
            'source': 'OpenStreetMap Nominatim',
            'status': 'estimated',
        }
    except (requests.RequestException, ValueError, KeyError) as exc:
        return {'available': False, 'error': str(exc)}


def fetch_open_meteo_weather(lat, lon):
    """Fetch current temperature, humidity, and 30-day rainfall total from Open-Meteo."""
    try:
        resp = requests.get(
            OPEN_METEO_URL,
            params={
                'latitude': lat,
                'longitude': lon,
                'current': 'temperature_2m,relative_humidity_2m,precipitation',
                'daily': 'precipitation_sum',
                'past_days': 30,
                'forecast_days': 1,
                'timezone': 'auto',
            },
            timeout=8,
        )
        resp.raise_for_status()
        data = resp.json()
        current = data.get('current') or {}
        daily_precip = (data.get('daily') or {}).get('precipitation_sum') or []
        rainfall_30d = round(sum(float(x) for x in daily_precip if x is not None), 2)
        temp = current.get('temperature_2m')
        humidity = current.get('relative_humidity_2m')
        return {
            'available': temp is not None and humidity is not None,
            'temperature': round(float(temp), 2) if temp is not None else None,
            'humidity': round(float(humidity), 2) if humidity is not None else None,
            'rainfall': rainfall_30d,
            'rainfall_note': '30-day cumulative precipitation from Open-Meteo',
            'source': 'Open-Meteo',
            'status': 'measured',
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        return {
            'available': False,
            'temperature': None,
            'humidity': None,
            'rainfall': None,
            'source': 'Open-Meteo',
            'status': 'unavailable',
            'error': str(exc),
        }


def _classify_usda_texture(sand_pct, silt_pct, clay_pct):
    if sand_pct is None or silt_pct is None or clay_pct is None:
        return 'Unknown'
    if clay_pct >= 40:
        return 'Clay'
    if clay_pct >= 27 and sand_pct <= 45:
        return 'Clay Loam'
    if sand_pct >= 70 and clay_pct < 15:
        return 'Sandy Loam'
    if silt_pct >= 50 and clay_pct < 27:
        return 'Silt Loam'
    return 'Loam'


def fetch_soilgrids_data(lat, lon):
    """Retrieve regional topsoil estimates (0-5 cm) from ISRIC SoilGrids v2.0."""
    try:
        resp = requests.get(
            SOILGRIDS_URL,
            params=[
                ('lat', lat),
                ('lon', lon),
                ('property', 'phh2o'),
                ('property', 'nitrogen'),
                ('property', 'soc'),
                ('property', 'clay'),
                ('property', 'sand'),
                ('property', 'silt'),
                ('depth', '0-5cm'),
                ('value', 'mean'),
            ],
            headers={'User-Agent': USER_AGENT},
            timeout=10,
        )
        resp.raise_for_status()
        layers = (resp.json().get('properties') or {}).get('layers') or []
        extracted = {}
        for layer in layers:
            name = layer.get('name')
            depths = layer.get('depths') or []
            if depths:
                val = (depths[0].get('values') or {}).get('mean')
                if val is not None:
                    extracted[name] = float(val)

        if not extracted:
            return {
                'available': False,
                'source': 'ISRIC SoilGrids v2.0',
                'status': 'unavailable',
                'note': 'No soil grid data returned for this coordinate (e.g. urban or water pixel).',
            }

        ph = round(extracted['phh2o'] / 10.0, 2) if 'phh2o' in extracted else None
        total_n_g_kg = round(extracted['nitrogen'] / 100.0, 2) if 'nitrogen' in extracted else None
        soc_g_kg = round(extracted['soc'] / 10.0, 2) if 'soc' in extracted else None
        clay_pct = round(extracted['clay'] / 10.0, 1) if 'clay' in extracted else None
        sand_pct = round(extracted['sand'] / 10.0, 1) if 'sand' in extracted else None
        silt_pct = round(extracted['silt'] / 10.0, 1) if 'silt' in extracted else None
        texture = _classify_usda_texture(sand_pct, silt_pct, clay_pct)

        return {
            'available': True,
            'ph_estimate': ph,
            'total_nitrogen_g_kg': total_n_g_kg,
            'organic_carbon_g_kg': soc_g_kg,
            'clay_pct': clay_pct,
            'sand_pct': sand_pct,
            'silt_pct': silt_pct,
            'texture_class': texture,
            'source': 'ISRIC SoilGrids v2.0 (0-5 cm)',
            'status': 'estimated',
            'note': 'Regional satellite-modeled topsoil estimate. Total N (g/kg) is not equivalent to lab-available NPK (kg/ha).',
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        return {
            'available': False,
            'source': 'ISRIC SoilGrids v2.0',
            'status': 'unavailable',
            'error': str(exc),
        }
