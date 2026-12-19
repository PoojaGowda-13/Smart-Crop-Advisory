import os
import re
from pathlib import Path

import numpy as np
import pandas as pd
import requests

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEFAULT_SOIL_PATH = BASE_DIR / 'ml' / 'data' / 'karnataka_soil_health.csv'

CANONICAL_ALIASES = {
    'Sample ID': 'sample_id',
    'Date': 'survey_date',
    'fiscal_year': 'fiscal_year',
    'Village': 'village',
    'village': 'village',
    'Block': 'block',
    'District': 'district',
    'district_as_per_lgd': 'district',
    'district_as_per_source': 'district_source',
    'State': 'state',
    'Status': 'record_status',
    'latitude': 'latitude',
    'longitude': 'longitude',
    'Available N (kg/ha)': 'nitrogen_kg_per_hectare',
    'nitrogen_kg_per_hectare': 'nitrogen_kg_per_hectare',
    'Available P (kg/ha)': 'phosphorous_kg_per_hectare',
    'phosphorous_kg_per_hectare': 'phosphorous_kg_per_hectare',
    'Available K (kg/ha)': 'potassium_kg_per_hectare',
    'potassium_kg_per_hectare': 'potassium_kg_per_hectare',
    'Available pH': 'ph',
    'ph': 'ph',
}

_CACHE = {'path': None, 'mtime': None, 'df': None}


def _clean_place(name):
    """Normalize bilingual/messy village, block, or district names for matching."""
    if not isinstance(name, str):
        return ''
    s = name.strip()
    if not s or s == '-':
        return ''
    # Extract English name inside parentheses if present, e.g. 'ಮಂಡಲಗುಡ್ಡ (Mandalgudda)'
    m = re.search(r'\(([^)]+)\)', s)
    if m:
        s = m.group(1)
    s = s.lower()
    s = re.sub(r'\b(district|taluk|taluka|hobli|block)\b', '', s)
    s = re.sub(r'[^a-z0-9\s]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s


def _parse_survey_year(val):
    if not isinstance(val, str):
        return 0
    years = re.findall(r'(20\d{2})', val)
    return max((int(y) for y in years), default=0)


def _haversine_km(lat1, lon1, lat2_arr, lon2_arr):
    r = 6371.0
    lat1_rad = np.radians(lat1)
    lon1_rad = np.radians(lon1)
    lat2_rad = np.radians(lat2_arr)
    lon2_rad = np.radians(lon2_arr)
    dlat = lat2_rad - lat1_rad
    dlon = lon2_rad - lon1_rad
    a = np.sin(dlat / 2.0) ** 2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon / 2.0) ** 2
    return 2.0 * r * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def get_dataset_path():
    custom = os.getenv('KARNATAKA_SOIL_DATASET_PATH', '').strip()
    return Path(custom) if custom else DEFAULT_SOIL_PATH


def ensure_dataset_cached(force_refresh=False):
    """
    Load and cache the Karnataka Soil Health dataset.
    Supports both the uploaded field-survey CSV (Available N/P/K/pH + Village/Block/District)
    and coordinate-based Dataful 24072 CSVs. Never fabricates data if unavailable.
    """
    path = get_dataset_path()
    url = os.getenv('KARNATAKA_SOIL_DATASET_URL', '').strip()

    if url and (force_refresh or not path.exists()):
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            resp = requests.get(url, timeout=30)
            resp.raise_for_status()
            path.write_bytes(resp.content)
        except requests.RequestException:
            pass

    if not path.exists():
        _CACHE.update({'path': str(path), 'mtime': None, 'df': None})
        return None

    mtime = path.stat().st_mtime
    if not force_refresh and _CACHE['df'] is not None and _CACHE['path'] == str(path) and _CACHE['mtime'] == mtime:
        return _CACHE['df']

    header = pd.read_csv(path, nrows=0).columns.tolist()
    usecols = [c for c in header if c in CANONICAL_ALIASES]
    df = pd.read_csv(path, usecols=usecols, low_memory=False)
    df = df.rename(columns={c: CANONICAL_ALIASES[c] for c in df.columns if c in CANONICAL_ALIASES})
    df = df.loc[:, ~df.columns.duplicated()]

    if 'state' in df.columns:
        state_norm = df['state'].fillna('').astype(str).str.strip().str.lower()
        df = df[state_norm == 'karnataka'].copy()

    for col in ('latitude', 'longitude', 'nitrogen_kg_per_hectare', 'phosphorous_kg_per_hectare', 'potassium_kg_per_hectare', 'ph'):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    nutrient_cols = [c for c in ('nitrogen_kg_per_hectare', 'phosphorous_kg_per_hectare', 'potassium_kg_per_hectare', 'ph') if c in df.columns]
    if not nutrient_cols:
        _CACHE.update({'path': str(path), 'mtime': mtime, 'df': pd.DataFrame()})
        return _CACHE['df']

    df = df.dropna(subset=nutrient_cols, how='all').copy()

    # Basic data-quality bounds (non-negative nutrients, plausible pH)
    for c in ('nitrogen_kg_per_hectare', 'phosphorous_kg_per_hectare', 'potassium_kg_per_hectare'):
        if c in df.columns:
            df.loc[(df[c] < 0) | (df[c] > 2000), c] = np.nan
    if 'ph' in df.columns:
        df.loc[(df['ph'] < 2.5) | (df['ph'] > 11.0), 'ph'] = np.nan

    if 'latitude' in df.columns and 'longitude' in df.columns:
        has_coords = df['latitude'].notna() & df['longitude'].notna()
        if has_coords.any():
            df = df[df['latitude'].between(11.0, 19.0) & df['longitude'].between(73.5, 79.0)].copy()

    year_col = 'fiscal_year' if 'fiscal_year' in df.columns else ('survey_date' if 'survey_date' in df.columns else None)
    df['_survey_year_str'] = df[year_col].fillna('').astype(str) if year_col else ''
    df['_survey_year_num'] = df['_survey_year_str'].map(_parse_survey_year)
    df['_village_norm'] = df['village'].fillna('').astype(str).map(_clean_place) if 'village' in df.columns else ''
    df['_block_norm'] = df['block'].fillna('').astype(str).map(_clean_place) if 'block' in df.columns else ''

    if 'district' in df.columns:
        df['_district_norm'] = df['district'].fillna('').astype(str).map(_clean_place)
    elif 'district_source' in df.columns:
        df['_district_norm'] = df['district_source'].fillna('').astype(str).map(_clean_place)
    else:
        df['_district_norm'] = ''

    _CACHE.update({'path': str(path), 'mtime': mtime, 'df': df})
    return df


def _unavailable_response(note, source='Karnataka Soil Health Dataset'):
    return {
        'available': False,
        'status': 'unavailable',
        'status_label': 'Data unavailable',
        'N': None,
        'P': None,
        'K': None,
        'ph': None,
        'source': source,
        'survey_year': None,
        'distance_km': None,
        'village': None,
        'district': None,
        'record_count': 0,
        'note': note,
    }


def _aggregate_pool(pool, status, status_label, nearest_dist=None, same_village=False):
    def _median_or_none(col):
        if col not in pool.columns:
            return None
        s = pool[col].dropna()
        return round(float(s.median()), 2) if not s.empty else None

    n_val = _median_or_none('nitrogen_kg_per_hectare')
    p_val = _median_or_none('phosphorous_kg_per_hectare')
    k_val = _median_or_none('potassium_kg_per_hectare')
    ph_val = _median_or_none('ph')

    top_row = pool.iloc[0]
    survey_year = str(top_row.get('_survey_year_str') or top_row.get('_survey_year_num') or 'Unknown')
    if re.match(r'^\d{2}-\d{2}-\d{4}$', survey_year):
        survey_year = survey_year[-4:]

    matched_village = str(top_row.get('village') or '')
    matched_district = str(top_row.get('district') or top_row.get('district_source') or '')

    if all(v is None for v in (n_val, p_val, k_val, ph_val)):
        return _unavailable_response('Matched soil records lacked valid N, P, K, or pH values.')

    dist_note = f', nearest: {nearest_dist} km' if nearest_dist is not None else ''
    return {
        'available': True,
        'status': status,
        'status_label': status_label,
        'N': n_val,
        'P': p_val,
        'K': k_val,
        'ph': ph_val,
        'units': {'N': 'kg/ha', 'P': 'kg/ha', 'K': 'kg/ha', 'ph': 'pH'},
        'source': 'Karnataka Soil Health Dataset',
        'survey_year': survey_year,
        'distance_km': nearest_dist,
        'village': matched_village,
        'district': matched_district,
        'same_village': bool(same_village),
        'record_count': int(len(pool)),
        'note': f'Median of {len(pool)} soil record(s) from {survey_year}{dist_note}.',
    }


def lookup_karnataka_soil(lat, lon, district='', village='', block='', max_radius_km=25.0, force_refresh=False):
    """
    Find representative N, P, K (kg/ha) and pH from Karnataka Soil Health records.
    Uses coordinates when present in the CSV; otherwise matches by Village -> Block -> District.
    Never invents values.
    """
    df = ensure_dataset_cached(force_refresh=force_refresh)
    if df is None or df.empty:
        return _unavailable_response(
            'Local Karnataka Soil Health dataset (ml/data/karnataka_soil_health.csv) is not installed or empty. '
            'Enter soil test values manually or upload a lab report.'
        )

    village_norm = _clean_place(village)
    block_norm = _clean_place(block)
    district_norm = _clean_place(district)

    has_coords = (
        'latitude' in df.columns
        and 'longitude' in df.columns
        and df['latitude'].notna().any()
        and df['longitude'].notna().any()
    )

    if has_coords:
        lat_mask = (df['latitude'] - lat).abs() <= 0.5
        lon_mask = (df['longitude'] - lon).abs() <= 0.5
        candidates = df[lat_mask & lon_mask].copy()
        if candidates.empty:
            candidates = df.copy()
        candidates['_dist_km'] = _haversine_km(lat, lon, candidates['latitude'].to_numpy(), candidates['longitude'].to_numpy())
        nearby = candidates[candidates['_dist_km'] <= max_radius_km].copy()
        if nearby.empty:
            return _unavailable_response(f'No verified soil health records found within {max_radius_km:g} km of ({lat:.4f}, {lon:.4f}).')

        same_village = nearby[nearby['_village_norm'] == village_norm] if village_norm else nearby.iloc[0:0]
        pool = same_village if not same_village.empty else nearby
        pool = pool.sort_values(by=['_survey_year_num', '_dist_km'], ascending=[False, True]).head(15)
        nearest_dist = round(float(pool.sort_values(by='_dist_km', ascending=True).iloc[0]['_dist_km']), 2)
        is_verified = (not same_village.empty) or (nearest_dist <= 5.0)
        return _aggregate_pool(
            pool,
            status='verified_nearby' if is_verified else 'regional_estimate',
            status_label='Verified nearby soil records' if is_verified else 'Regional estimate',
            nearest_dist=nearest_dist,
            same_village=not same_village.empty,
        )

    # Location-name lookup (Village -> Block -> District) when CSV has no lat/lon
    same_village = df[df['_village_norm'] == village_norm] if village_norm else df.iloc[0:0]
    if not same_village.empty:
        pool = same_village.sort_values(by='_survey_year_num', ascending=False).head(30)
        return _aggregate_pool(pool, 'verified_nearby', 'Verified nearby soil records', same_village=True)

    same_block = df[df['_block_norm'] == block_norm] if block_norm else df.iloc[0:0]
    if not same_block.empty:
        pool = same_block.sort_values(by='_survey_year_num', ascending=False).head(30)
        return _aggregate_pool(pool, 'verified_nearby', 'Verified nearby soil records')

    same_district = df[df['_district_norm'] == district_norm] if district_norm else df.iloc[0:0]
    if not same_district.empty:
        pool = same_district.sort_values(by='_survey_year_num', ascending=False).head(50)
        return _aggregate_pool(pool, 'regional_estimate', 'Regional estimate')

    place = ', '.join(x for x in (village, block, district) if x) or f'({lat:.4f}, {lon:.4f})'
    return _unavailable_response(f'No Karnataka soil health records found for {place}. Please enter soil test values manually or upload a lab report.')
