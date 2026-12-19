"""Print exact real-dataset acquisition steps.
This script intentionally does not download or synthesize datasets.
"""
from pathlib import Path

base = Path(__file__).resolve().parent
print('Crop Recommendation Dataset:')
print('  Kaggle: Atharva Ingle / Crop Recommendation Dataset')
print(f'  Place CSV as: {base}/data/Crop_recommendation.csv')
print()
print('PlantVillage:')
print('  Kaggle: New Plant Diseases Dataset (Augmented) or PlantVillage')
print(f'  Extract class folders under: {base}/data/PlantVillage')
