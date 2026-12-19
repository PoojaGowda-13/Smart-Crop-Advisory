# Smart Crop Advisory and Disease Detection System Using AI

A submission-ready Flask and TensorFlow project for crop recommendation and plant disease detection with English and Kannada support.

## Status
The Flask application, bilingual English/Kannada UI, MySQL database schema/seeding, and both ML models (Crop Recommendation and PlantVillage Disease Detection) are implemented, trained on real datasets, and verified. Local MySQL (`127.0.0.1:3306`, database `smart_crop_advisory`) has been initialized and tested end-to-end with the Flask API.

## Architecture
Flask app factory + blueprints, SQLAlchemy/MySQL, scikit-learn crop models, MobileNetV2 PlantVillage disease model, Chart.js dashboard, Werkzeug authentication, and JSON i18n.

```mermaid
flowchart LR
  U[Browser] --> F[Flask]
  F --> C[Crop API]
  F --> D[Disease API]
  C --> M[Crop joblib model]
  D --> N[MobileNetV2 Keras model]
  F --> DB[(MySQL)]
  DB --> H[History]
  DB --> Dash[Dashboard]
```

## Dataset sources
- Crop Recommendation Dataset by Atharva Ingle: Kaggle. Place `Crop_recommendation.csv` in `ml/data/`.
- PlantVillage / New Plant Diseases Dataset (Augmented): Kaggle. Extract class folders under `ml/data/PlantVillage/`. These datasets retain their original licenses and require Kaggle download acceptance.
- Run `python ml/download_datasets.py` for exact paths.

## Setup — macOS
```bash
cd smart-crop-advisory
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

## Setup — Linux
```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

## Setup — Windows
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Install MySQL 8, create/update credentials in `.env`, execute `database/schema.sql`, then:
```bash
python database/init_db.py
python ml/train_crop_model.py
python ml/train_disease_model.py
python run.py
```

## API
- `POST /api/crop/predict` — top-3 real crop predictions.
- `POST /api/disease/predict` — top-3 real disease predictions and uncertainty handling.
- `GET /api/diseases`
- `GET /api/diseases/<id>`
- `GET /api/dashboard/stats`
- `GET/DELETE /api/history`
- `GET /api/history/export`

## Tests
```bash
pytest -q
python app/static/i18n/compare_keys.py
python ml/evaluate.py
```

## Real metrics
Crop training was executed against the 2,200-row real Crop Recommendation Dataset. Naive Bayes was selected by held-out test accuracy:

- 5-fold CV accuracy: 99.488636%
- Held-out accuracy: 99.545455%
- Weighted precision: 99.586777%
- Weighted recall: 99.545455%
- Weighted F1: 99.544315%

Real comparison artifacts are in `ml/reports/crop_model_comparison.csv`, `crop_evaluation.json`, `crop_confusion_matrix.png`, and `crop_model_comparison.png`.

### Disease Detection (MobileNetV2)
Trained on the 38-class PlantVillage-family augmented dataset (60,343 images; `Background_without_leaves` excluded), evaluated on the 12,068-image validation split:

- Best validation accuracy: 98.19% (`0.981853`)
- Weighted precision: 98.25% (`0.982456`)
- Weighted recall: 98.19% (`0.981853`)
- Weighted F1: 98.18% (`0.981777`)

Saved artifacts: `ml/saved_models/plant_disease.keras`, `ml/saved_models/disease_classes.json`, `ml/reports/disease_classification_report.json`, `ml/reports/disease_confusion_matrix.png`, and `ml/reports/disease_training_curves.png`.

### Database Verification
MySQL was tested locally against `127.0.0.1:3306` (`smart_crop_advisory`): `database/schema.sql` and `database/init_db.py` seeded 22 crops and 38 diseases, and `/api/diseases`, `/api/crop/predict`, `/api/disease/predict`, and `/api/dashboard/stats` were verified against MySQL.

## Kannada review notice
Kannada disease and crop translations were provisionally added. A native Kannada-speaking agriculture reviewer must verify terminology and treatment text before deployment.

## Limitations
- Requires real downloaded datasets and MySQL.
- Disease training and prediction require TensorFlow-compatible CPU/GPU support.
- Chemical recommendations are advisory only; never apply chemicals without local agronomist/KVK guidance.
