import os, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app import create_app, DB
from app.models.entities import Crop, Disease

BASE = Path(__file__).resolve().parent
app = create_app()

with app.app_context():
    DB.create_all()

    crops = json.loads((BASE / 'seed_crops.json').read_text(encoding='utf-8'))
    for item in crops:
        if not DB.session.query(Crop).filter_by(name=item['name']).first():
            DB.session.add(Crop(**item))

    disease_path = BASE / 'seed_diseases.json'
    if disease_path.exists():
        diseases = json.loads(disease_path.read_text(encoding='utf-8'))
        for item in diseases:
            if not DB.session.query(Disease).filter_by(class_name=item['class_name']).first():
                DB.session.add(Disease(**item))

    DB.session.commit()
    print('Database tables and seed data initialized.')
