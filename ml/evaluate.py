import json
from pathlib import Path

base = Path(__file__).resolve().parent
crop = base/'reports'/ 'crop_evaluation.json'
disease = base/'reports'/ 'disease_classification_report.json'

print('Real evaluation artifacts:')
print(json.dumps({'crop_evaluation_exists':crop.exists(),'disease_report_exists':disease.exists()},indent=2))
if crop.exists(): print(crop.read_text(encoding='utf-8'))
if disease.exists(): print(disease.read_text(encoding='utf-8'))
