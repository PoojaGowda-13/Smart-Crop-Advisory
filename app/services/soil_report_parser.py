import csv
import io
import json
import re
import zlib


PATTERNS = {
    'N': [
        r'(?:nitrogen(?:\s*\(N\))?|available\s*n|\bN\b)\s*[:=\-]?\s*(\d+(?:\.\d+)?)',
    ],
    'P': [
        r'(?:phosphor(?:us|ous)(?:\s*\(P\))?|available\s*p|\bP\b)\s*[:=\-]?\s*(\d+(?:\.\d+)?)',
    ],
    'K': [
        r'(?:potassium(?:\s*\(K\))?|available\s*k|\bK\b)\s*[:=\-]?\s*(\d+(?:\.\d+)?)',
    ],
    'ph': [
        r'(?:soil\s*pH|\bpH\b)\s*[:=\-]?\s*(\d+(?:\.\d+)?)',
    ],
}


def _extract_pdf_text_fallback(raw_bytes):
    """Extract readable ASCII/UTF-8 text from uncompressed or FlateDecode PDF streams."""
    chunks = [raw_bytes.decode('latin-1', errors='ignore')]
    for match in re.finditer(rb'stream\r?\n(.*?)\r?\nendstream', raw_bytes, re.DOTALL):
        try:
            decompressed = zlib.decompress(match.group(1))
            chunks.append(decompressed.decode('latin-1', errors='ignore'))
        except zlib.error:
            pass
    return '\n'.join(chunks)


def parse_soil_report(filename, raw_bytes):
    """Extract N, P, K, and pH from uploaded TXT, CSV, JSON, or text-based PDF soil reports."""
    ext = (filename.rsplit('.', 1)[-1] if '.' in filename else '').lower()
    extracted = {}

    if ext == 'json':
        try:
            obj = json.loads(raw_bytes.decode('utf-8', errors='ignore'))
            if isinstance(obj, dict):
                lower_map = {str(k).strip().lower(): v for k, v in obj.items()}
                for target, keys in [
                    ('N', ('n', 'nitrogen')),
                    ('P', ('p', 'phosphorus', 'phosphorous')),
                    ('K', ('k', 'potassium')),
                    ('ph', ('ph', 'soil_ph')),
                ]:
                    for k in keys:
                        if k in lower_map and lower_map[k] is not None:
                            extracted[target] = float(lower_map[k])
                            break
        except (ValueError, TypeError):
            pass

    if not extracted and ext == 'csv':
        try:
            text = raw_bytes.decode('utf-8', errors='ignore')
            reader = csv.DictReader(io.StringIO(text))
            for row in reader:
                lower_map = {str(k).strip().lower(): v for k, v in row.items() if k}
                for target, keys in [
                    ('N', ('n', 'nitrogen')),
                    ('P', ('p', 'phosphorus', 'phosphorous')),
                    ('K', ('k', 'potassium')),
                    ('ph', ('ph', 'soil_ph')),
                ]:
                    for k in keys:
                        if k in lower_map and str(lower_map[k]).strip():
                            try:
                                extracted[target] = float(lower_map[k])
                                break
                            except ValueError:
                                pass
                if extracted:
                    break
        except csv.Error:
            pass

    if not extracted:
        text = _extract_pdf_text_fallback(raw_bytes) if ext == 'pdf' else raw_bytes.decode('utf-8', errors='ignore')
        for field, regexes in PATTERNS.items():
            for pat in regexes:
                m = re.search(pat, text, re.IGNORECASE)
                if m:
                    try:
                        extracted[field] = float(m.group(1))
                        break
                    except ValueError:
                        pass

    missing = [f for f in ('N', 'P', 'K', 'ph') if f not in extracted]
    return {
        'extracted': extracted,
        'missing': missing,
        'source': f'Soil Test Report ({filename})',
        'status': 'measured' if extracted else 'unavailable',
    }
