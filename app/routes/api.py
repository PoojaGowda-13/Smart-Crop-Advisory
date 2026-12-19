import csv
import io
import json
import logging
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from flask import Blueprint, request, jsonify, session, send_file, current_app
from flask_wtf import CSRFProtect
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func
from werkzeug.utils import secure_filename

from app import DB, csrf
from app.models.entities import Crop, Disease, CropPrediction, DiseasePrediction
from app.services.location_weather import (
    reverse_geocode,
    geocode_place,
    fetch_open_meteo_weather,
    fetch_soilgrids_data,
)
from app.services.soil_vision import analyze_soil_image
from app.services.soil_report_parser import parse_soil_report
from app.services.karnataka_soil import lookup_karnataka_soil

api_bp = Blueprint('api', __name__)
csrf.exempt(api_bp)


def ok(data=None, message='Success', code=200, lang='en'):
    return jsonify(status='success', data=data, message=message, lang=lang), code


def error(message, code=400, lang='en'):
    return jsonify(status='error', data=None, message=message, lang=lang), code


def request_lang():
    lang = request.args.get('lang') or request.form.get('lang') or (request.get_json(silent=True) or {}).get('lang') or session.get('lang','en')
    return lang if lang in ('en','kn') else 'en'


def current_user_id():
    user = session.get('user')
    return user['id'] if user else None


@api_bp.route('/crop/ranges', methods=['GET'])
def crop_ranges():
    lang = request_lang()
    path = Path(current_app.config['CROP_MODEL_DIR']) / 'crop_ranges.json'
    if not path.exists():
        return error('Crop model is not trained. Download the real dataset and run ml/train_crop_model.py.', 503, lang)
    return ok(json.loads(path.read_text(encoding='utf-8')), lang=lang)


@api_bp.route('/crop/predict', methods=['POST'])
def crop_predict():
    lang = request_lang()
    payload = request.get_json(silent=True) or {}
    required = ['N','P','K','temperature','humidity','ph','rainfall']
    missing = [key for key in required if key not in payload or payload[key] in (None, '')]
    if missing:
        return error('Missing fields: ' + ', '.join(missing), 422, lang)

    ranges_path = Path(current_app.config['CROP_MODEL_DIR']) / 'crop_ranges.json'
    model_path = Path(current_app.config['CROP_MODEL_DIR']) / 'crop_recommendation.joblib'
    if not model_path.exists() or not ranges_path.exists():
        return error('Crop model is not trained. Download the real dataset and run ml/train_crop_model.py.', 503, lang)

    try:
        values = {key: float(payload[key]) for key in required}
    except (TypeError, ValueError):
        return error('All input values must be numeric', 422, lang)

    ranges = json.loads(ranges_path.read_text(encoding='utf-8'))
    mapping = {'N':'N','P':'P','K':'K','temperature':'temperature','humidity':'humidity','ph':'ph','rainfall':'rainfall'}
    for key in required:
        minimum = ranges[mapping[key]]['min']
        maximum = ranges[mapping[key]]['max']
        if not minimum <= values[key] <= maximum:
            if lang == 'kn':
                return error(f'{key} ಮೌಲ್ಯ {minimum:g} ರಿಂದ {maximum:g} ನಡುವೆ ಇರಬೇಕು', 422, lang)
            return error(f'{key} must be between {minimum:g} and {maximum:g}', 422, lang)

    model = current_app.extensions.setdefault('models', {}).get('crop')
    if model is None:
        model = joblib.load(model_path)
        current_app.extensions['models']['crop'] = model

    features = pd.DataFrame([{
        'N': values['N'], 'P': values['P'], 'K': values['K'],
        'temperature': values['temperature'], 'humidity': values['humidity'],
        'ph': values['ph'], 'rainfall': values['rainfall'],
    }])
    if hasattr(model, 'predict_proba'):
        probabilities = model.predict_proba(features)[0]
        classes = model.classes_
    else:
        prediction = model.predict(features)[0]
        probabilities = np.array([1.0])
        classes = np.array([prediction])
    order = np.argsort(probabilities)[::-1][:3]
    top3 = []
    for i in order:
        crop_key = str(classes[i])
        conf = round(float(probabilities[i]) * 100, 2)
        crop_row = DB.session.query(Crop).filter_by(name=crop_key).first()
        guidance = None
        crop_display = crop_key
        if crop_row:
            crop_display = crop_row.name_kn if lang == 'kn' else crop_row.name
            guidance = {
                'season': crop_row.season_kn if lang == 'kn' else crop_row.season_en,
                'soil': crop_row.soil_kn if lang == 'kn' else crop_row.soil_en,
                'water': crop_row.water_kn if lang == 'kn' else crop_row.water_en,
            }
        reasons = _build_crop_reasons(values, lang)
        top3.append({
            'crop': crop_key,
            'crop_display': crop_display,
            'confidence': conf,
            'reasons': reasons,
            'guidance': guidance,
        })

    crop_info = top3[0]['guidance'] and {
        'name': top3[0]['crop_display'],
        **top3[0]['guidance'],
    }

    record = CropPrediction(user_id=current_user_id(), nitrogen=values['N'], phosphorus=values['P'], potassium=values['K'], temperature=values['temperature'], humidity=values['humidity'], ph=values['ph'], rainfall=values['rainfall'], result=top3[0]['crop'], confidence=top3[0]['confidence'], top3_json=top3)
    DB.session.add(record); DB.session.commit()
    return ok({'top3': top3, 'crop_info': crop_info, 'prediction_id': record.id}, lang=lang)


def _build_crop_reasons(values, lang='en'):
    if lang == 'kn':
        return [
            f"ತಾಪಮಾನ {values['temperature']:g}°C ಮತ್ತು ತೇವಾಂಶ {values['humidity']:g}%",
            f"ಮಳೆ {values['rainfall']:g} mm ಮತ್ತು ಮಣ್ಣಿನ pH {values['ph']:g}",
            f"NPK: N={values['N']:g}, P={values['P']:g}, K={values['K']:g}",
        ]
    return [
        f"Climate match: {values['temperature']:g}°C temperature, {values['humidity']:g}% humidity",
        f"Water & pH match: {values['rainfall']:g} mm rainfall, pH {values['ph']:g}",
        f"Soil nutrients: N={values['N']:g}, P={values['P']:g}, K={values['K']:g}",
    ]


@api_bp.route('/location/detect', methods=['POST'])
def location_detect():
    lang = request_lang()
    payload = request.get_json(silent=True) or {}
    query = (payload.get('query') or '').strip()
    lat = payload.get('lat')
    lon = payload.get('lon')

    if query:
        loc = geocode_place(query)
        if not loc.get('available'):
            return error(loc.get('error') or 'Location not found', 404, lang)
        lat = loc['latitude']
        lon = loc['longitude']
    else:
        try:
            lat = float(lat)
            lon = float(lon)
        except (TypeError, ValueError):
            return error('Valid latitude and longitude or location query are required.', 422, lang)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            return error('Coordinates are out of valid range.', 422, lang)
        loc = reverse_geocode(lat, lon)

    weather = fetch_open_meteo_weather(lat, lon)
    soil = fetch_soilgrids_data(lat, lon)
    karnataka_soil = lookup_karnataka_soil(
        lat, lon,
        district=loc.get('district', ''),
        village=loc.get('village', ''),
    )
    return ok({'location': loc, 'weather': weather, 'soil': soil, 'karnataka_soil': karnataka_soil}, lang=lang)


@api_bp.route('/soil/refresh', methods=['POST'])
def soil_refresh():
    lang = request_lang()
    payload = request.get_json(silent=True) or {}
    try:
        lat = float(payload.get('lat'))
        lon = float(payload.get('lon'))
    except (TypeError, ValueError):
        return error('Valid latitude and longitude are required to refresh soil data.', 422, lang)

    karnataka_soil = lookup_karnataka_soil(
        lat, lon,
        district=(payload.get('district') or '').strip(),
        village=(payload.get('village') or '').strip(),
        force_refresh=True,
    )
    soil = fetch_soilgrids_data(lat, lon)
    return ok({'karnataka_soil': karnataka_soil, 'soil': soil}, lang=lang)


@api_bp.route('/soil/analyze-image', methods=['POST'])
def soil_analyze_image():
    lang = request_lang()
    if 'image' not in request.files:
        return error('No soil image file provided', 422, lang)
    file = request.files['image']
    if not file.filename:
        return error('No soil image file selected', 422, lang)

    ext = Path(secure_filename(file.filename)).suffix.lower()
    if ext not in {'.jpg', '.jpeg', '.png'}:
        return error('Only JPG, JPEG and PNG files are allowed', 422, lang)

    upload_dir = Path(current_app.config['UPLOAD_FOLDER'])
    upload_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = upload_dir / f'soil_{uuid.uuid4().hex}{ext}'
    file.save(tmp_path)
    try:
        with Image.open(tmp_path) as image:
            if (image.format or '').lower() not in ('jpeg', 'png'):
                raise UnidentifiedImageError
            image.load()
        result = analyze_soil_image(tmp_path, lang=lang)
    except (UnidentifiedImageError, OSError, ValueError):
        return error('The uploaded file is not a valid JPG or PNG image', 422, lang)
    finally:
        tmp_path.unlink(missing_ok=True)

    return ok(result, lang=lang)


@api_bp.route('/soil/parse-report', methods=['POST'])
def soil_parse_report():
    lang = request_lang()
    if 'report' not in request.files:
        return error('No soil report file provided', 422, lang)
    file = request.files['report']
    if not file.filename:
        return error('No soil report file selected', 422, lang)

    ext = Path(secure_filename(file.filename)).suffix.lower()
    if ext not in {'.txt', '.csv', '.json', '.pdf'}:
        return error('Supported soil report formats: TXT, CSV, JSON, PDF', 422, lang)

    raw_bytes = file.read()
    if not raw_bytes:
        return error('Uploaded soil report is empty', 422, lang)

    parsed = parse_soil_report(secure_filename(file.filename), raw_bytes)
    return ok(parsed, lang=lang)


@api_bp.route('/disease/predict', methods=['POST'])
def disease_predict():
    lang = request_lang()
    if 'image' not in request.files:
        return error('No image file provided', 422, lang)
    file = request.files['image']
    if not file.filename:
        return error('No image file selected', 422, lang)

    allowed = {'jpg','jpeg','png'}
    filename = secure_filename(file.filename)
    ext = filename.rsplit('.',1)[-1].lower() if '.' in filename else ''
    if ext not in allowed:
        return error('Only JPG, JPEG and PNG files are allowed', 422, lang)

    random_name = f'{uuid.uuid4().hex}.{ext}'
    upload_dir = Path(current_app.config['UPLOAD_FOLDER']); upload_dir.mkdir(parents=True, exist_ok=True)
    path = upload_dir / random_name
    file.save(path)

    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            if image.format.lower() not in ('jpeg','png'):
                raise UnidentifiedImageError
            image.load()
    except (UnidentifiedImageError, OSError, ValueError):
        path.unlink(missing_ok=True)
        return error('The uploaded file is not a valid JPG or PNG image', 422, lang)

    model_path = Path(current_app.config['CROP_MODEL_DIR']) / 'plant_disease.keras'
    classes_path = Path(current_app.config['CROP_MODEL_DIR']) / 'disease_classes.json'
    if not model_path.exists() or not classes_path.exists():
        path.unlink(missing_ok=True)
        return error('Disease model is not trained. Download PlantVillage and run ml/train_disease_model.py.', 503, lang)

    import tensorflow as tf
    models = current_app.extensions.setdefault('models', {})
    model = models.get('disease')
    if model is None:
        model = tf.keras.models.load_model(model_path)
        models['disease'] = model
    class_map = json.loads(classes_path.read_text(encoding='utf-8'))

    image = tf.keras.utils.load_img(path, target_size=(224,224))
    array = tf.keras.utils.img_to_array(image)
    array = np.expand_dims(array, axis=0)
    probs = model.predict(array, verbose=0)[0]
    order = np.argsort(probs)[::-1][:3]
    top3 = [{'class_name': class_map[str(i)], 'confidence': round(float(probs[i])*100,2)} for i in order]

    threshold = current_app.config['LOW_CONFIDENCE_THRESHOLD']
    uncertain = float(probs[order[0]]) < threshold
    best = top3[0]['class_name']
    record = DiseasePrediction(user_id=current_user_id(), image_path=str(path.relative_to(Path(current_app.root_path).parent)), result=best if not uncertain else 'uncertain', confidence=top3[0]['confidence'], top3_json=top3)
    DB.session.add(record); DB.session.commit()

    disease = DB.session.query(Disease).filter_by(class_name=best).first()
    disease_data = None
    if disease:
        disease_data = {
            'id': disease.id,
            'crop': disease.crop,
            'name': disease.disease_name_kn if lang=='kn' else disease.disease_name_en,
            'symptoms': disease.symptoms_kn if lang=='kn' else disease.symptoms_en,
            'causes': disease.causes_kn if lang=='kn' else disease.causes_en,
            'prevention': disease.prevention_kn if lang=='kn' else disease.prevention_en,
            'organic': disease.organic_kn if lang=='kn' else disease.organic_en,
            'chemical': disease.chemical_kn if lang=='kn' else disease.chemical_en,
            'severity': disease.severity,
            'disclaimer': 'ಗ್ರಾಮೀಣ ಕೃಷಿ ಅಧಿಕಾರಿ ಅಥವಾ KVK ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ' if lang=='kn' else 'Advisory only — consult a local agriculture officer or KVK before applying chemicals.',
        }

    message = 'Uncertain, please upload a clearer leaf image' if uncertain and lang=='en' else ('ಅನಿಶ್ಚಿತ, ದಯವಿಟ್ಟು ಸ್ಪಷ್ಟ ಎಲೆಯ ಚಿತ್ರವನ್ನು ಅಪ್ಲೋಡ್ ಮಾಡಿ' if uncertain else 'Prediction complete')
    return ok({'top3': top3, 'uncertain': uncertain, 'disease': disease_data, 'prediction_id': record.id}, message=message, lang=lang)


@api_bp.route('/diseases', methods=['GET'])
def diseases():
    lang = request_lang(); query = request.args.get('q','').strip(); severity = request.args.get('severity','').strip()
    records = DB.session.query(Disease)
    if query:
        pattern = f'%{query}%'
        records = records.filter(DB.or_(Disease.disease_name_en.ilike(pattern), Disease.disease_name_kn.ilike(pattern), Disease.crop.ilike(pattern)))
    if severity:
        records = records.filter_by(severity=severity)
    items = []
    for item in records.order_by(Disease.disease_name_en).all():
        items.append({'id':item.id,'class_name':item.class_name,'crop':item.crop,'name':item.disease_name_kn if lang=='kn' else item.disease_name_en,'severity':item.severity})
    return ok(items, lang=lang)


@api_bp.route('/diseases/<int:disease_id>', methods=['GET'])
def disease_detail(disease_id):
    lang=request_lang(); item=DB.session.get(Disease,disease_id)
    if not item: return error('Disease not found',404,lang)
    data={'id':item.id,'class_name':item.class_name,'crop':item.crop,
          'name':item.disease_name_kn if lang=='kn' else item.disease_name_en,
          'symptoms':item.symptoms_kn if lang=='kn' else item.symptoms_en,
          'causes':item.causes_kn if lang=='kn' else item.causes_en,
          'prevention':item.prevention_kn if lang=='kn' else item.prevention_en,
          'organic':item.organic_kn if lang=='kn' else item.organic_en,
          'chemical':item.chemical_kn if lang=='kn' else item.chemical_en,
          'severity':item.severity,
          'disclaimer': 'ಗ್ರಾಮೀಣ ಕೃಷಿ ಅಧಿಕಾರಿ ಅಥವಾ KVK ಅವರನ್ನು ಸಂಪರ್ಕಿಸಿ' if lang=='kn' else 'Advisory only — consult a local agriculture officer or KVK before applying chemicals.'}
    return ok(data,lang=lang)


@api_bp.route('/dashboard/stats', methods=['GET'])
def dashboard_stats():
    lang=request_lang(); uid=current_user_id()
    if not current_app.config.get('TESTING') and not uid:
        return error('Authentication required', 401, lang)
    crop_q=DB.session.query(CropPrediction); disease_q=DB.session.query(DiseasePrediction)
    if uid:
        crop_q=crop_q.filter_by(user_id=uid); disease_q=disease_q.filter_by(user_id=uid)
    crop_count=crop_q.count(); disease_count=disease_q.count()
    crop_conf=[r.confidence for r in crop_q.all()]; disease_conf=[r.confidence for r in disease_q.all()]
    avg_conf=(sum(crop_conf+disease_conf)/len(crop_conf+disease_conf)) if crop_conf+disease_conf else 0
    crop_rows=crop_q.with_entities(CropPrediction.result,func.count(CropPrediction.id)).group_by(CropPrediction.result).all()
    disease_rows=disease_q.with_entities(DiseasePrediction.result,func.count(DiseasePrediction.id)).group_by(DiseasePrediction.result).all()
    recent=[]
    for r in crop_q.order_by(CropPrediction.created_at.desc()).limit(5).all():
        recent.append({'type':'crop','id':r.id,'result':r.result,'confidence':r.confidence,'created_at':r.created_at.isoformat()})
    for r in disease_q.order_by(DiseasePrediction.created_at.desc()).limit(5).all():
        recent.append({'type':'disease','id':r.id,'result':r.result,'confidence':r.confidence,'created_at':r.created_at.isoformat()})
    recent.sort(key=lambda x:x['created_at'],reverse=True)
    healthy=sum(count for name,count in disease_rows if name.endswith('___healthy'))
    diseased=disease_count-healthy

    # Aggregate daily prediction volume from real database rows.
    daily = {}
    for r in crop_q.with_entities(CropPrediction.created_at).all():
        key = r.created_at.date().isoformat(); daily[key] = daily.get(key,0)+1
    for r in disease_q.with_entities(DiseasePrediction.created_at).all():
        key = r.created_at.date().isoformat(); daily[key] = daily.get(key,0)+1

    return ok({'total_crop_predictions':crop_count,'total_disease_detections':disease_count,'most_recommended_crop':sorted(crop_rows,key=lambda x:x[1],reverse=True)[0][0] if crop_rows else None,'most_detected_disease':sorted(disease_rows,key=lambda x:x[1],reverse=True)[0][0] if disease_rows else None,'average_confidence':round(avg_conf,2),'crop_distribution':dict(crop_rows),'disease_distribution':dict(disease_rows),'healthy_vs_diseased':{'healthy':healthy,'diseased':diseased},'predictions_over_time':daily,'recent':recent[:10]},lang=lang)


@api_bp.route('/history', methods=['GET'])
def history():
    lang=request_lang(); kind=request.args.get('type','crop'); page=max(int(request.args.get('page','1')),1); per_page=min(max(int(request.args.get('per_page','10')),1),100); search=request.args.get('q','').strip(); uid=current_user_id()
    if kind=='disease':
        query=DB.session.query(DiseasePrediction)
        if uid: query=query.filter_by(user_id=uid)
        if search: query=query.filter(DiseasePrediction.result.ilike(f'%{search}%'))
        pagination=query.order_by(DiseasePrediction.created_at.desc()).paginate(page=page,per_page=per_page,error_out=False)
        items=[{'id':r.id,'result':r.result,'confidence':r.confidence,'image_path':r.image_path,'top3':r.top3_json,'created_at':r.created_at.isoformat()} for r in pagination.items]
    else:
        query=DB.session.query(CropPrediction)
        if uid: query=query.filter_by(user_id=uid)
        if search: query=query.filter(CropPrediction.result.ilike(f'%{search}%'))
        pagination=query.order_by(CropPrediction.created_at.desc()).paginate(page=page,per_page=per_page,error_out=False)
        items=[{'id':r.id,'result':r.result,'confidence':r.confidence,'top3':r.top3_json,'N':r.nitrogen,'P':r.phosphorus,'K':r.potassium,'temperature':r.temperature,'humidity':r.humidity,'ph':r.ph,'rainfall':r.rainfall,'created_at':r.created_at.isoformat()} for r in pagination.items]
    return ok({'items':items,'page':page,'pages':pagination.pages,'total':pagination.total},lang=lang)


@api_bp.route('/history/<kind>/<int:item_id>', methods=['GET','DELETE'])
def history_item(kind,item_id):
    lang=request_lang(); uid=current_user_id(); model=CropPrediction if kind=='crop' else DiseasePrediction
    if kind not in ('crop','disease'): return error('Invalid history type',400,lang)
    record=DB.session.get(model,item_id)
    if not record or (uid and record.user_id!=uid): return error('History item not found',404,lang)
    if request.method=='DELETE':
        DB.session.delete(record); DB.session.commit(); return ok({'id':item_id},'Deleted',200,lang)
    data={column.name:getattr(record,column.name) for column in model.__table__.columns}
    data['created_at']=record.created_at.isoformat()
    data['top3']=record.top3_json
    return ok(data,lang=lang)


@api_bp.route('/history/export', methods=['GET'])
def history_export():
    kind=request.args.get('type','crop'); uid=current_user_id(); output=io.StringIO(); writer=csv.writer(output)
    if kind=='disease':
        query=DB.session.query(DiseasePrediction)
        if uid: query=query.filter_by(user_id=uid)
        writer.writerow(['id','image_path','result','confidence','created_at'])
        for r in query.order_by(DiseasePrediction.created_at.desc()).all(): writer.writerow([r.id,r.image_path,r.result,r.confidence,r.created_at.isoformat()])
    else:
        query=DB.session.query(CropPrediction)
        if uid: query=query.filter_by(user_id=uid)
        writer.writerow(['id','N','P','K','temperature','humidity','ph','rainfall','result','confidence','created_at'])
        for r in query.order_by(CropPrediction.created_at.desc()).all(): writer.writerow([r.id,r.nitrogen,r.phosphorus,r.potassium,r.temperature,r.humidity,r.ph,r.rainfall,r.result,r.confidence,r.created_at.isoformat()])
    data=io.BytesIO(output.getvalue().encode('utf-8-sig')); data.seek(0)
    return send_file(data,mimetype='text/csv',as_attachment=True,download_name=f'{kind}_history.csv')
