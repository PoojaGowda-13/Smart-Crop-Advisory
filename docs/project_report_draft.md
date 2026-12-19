# Project Report Draft

## Abstract
This project proposes an advisory platform that combines scikit-learn crop models and a MobileNetV2 PlantVillage classifier. It provides bilingual output, MySQL history, analytics and a disease knowledge base.

## Introduction
Agricultural decisions require environmental data and accurate diagnosis. This system provides accessible web-based advisory support.

## Problem Statement
Manual decisions can be slow, inconsistent and difficult to scale, especially for farmers with limited access to specialists.

## Objectives
- Compare six crop ML algorithms.
- Detect 38 PlantVillage classes using transfer learning.
- Provide secure, bilingual, persistent web advisory.
- Visualize real prediction data and history.

## Literature Survey
To be expanded with recent journals covering precision agriculture, crop recommendation, deep learning plant disease detection and transfer learning.

## Methodology
Crop data is split, scaled where required, trained with six algorithms and cross-validated. Disease images use MobileNetV2 with augmentation and fine-tuning.

## Implementation
Flask app factory, REST APIs, SQLAlchemy/MySQL, TensorFlow/Keras and vanilla JavaScript frontend.

## Results
### Crop Recommendation
Evaluated on the 2,200-row Crop Recommendation dataset (440 held-out test rows). Naive Bayes achieved the highest held-out test accuracy among six compared algorithms (`ml/reports/crop_model_comparison.csv`, `ml/reports/crop_evaluation.json`):
- 5-fold CV accuracy: 99.49% (`0.994886`)
- Held-out test accuracy: 99.55% (`0.995455`)
- Weighted precision: 99.59% (`0.995868`)
- Weighted recall: 99.55% (`0.995455`)
- Weighted F1: 99.54% (`0.995443`)

### Plant Disease Detection
Trained with MobileNetV2 on the 38-class PlantVillage-family dataset (60,343 images; `Background_without_leaves` excluded), evaluated on the 12,068-image validation split (`ml/reports/disease_classification_report.json`):
- Best validation accuracy: 98.19% (`0.981853`)
- Weighted precision: 98.25% (`0.982456`)
- Weighted recall: 98.19% (`0.981853`)
- Weighted F1: 98.18% (`0.981777`)

### System & Database Verification
All 13 automated `pytest` tests and English/Kannada i18n key parity checks (62 keys each, zero Devanagari characters) pass. MySQL (`smart_crop_advisory` on `127.0.0.1:3306`) was tested with `database/schema.sql`, `database/init_db.py` (22 crops, 38 diseases), and live crop/disease/dashboard API requests.

## Conclusion
The project architecture supports real, auditable ML deployment with bilingual advisory and per-user history.

## Future Scope
Offline mobile support, multilingual expansion, KVK integration, geolocation and real-time weather APIs.

# 15 Viva Questions
1. Why Flask? Lightweight modular Python web framework.
2. Why MobileNetV2? Efficient transfer-learning architecture for CPU/mobile deployment.
3. Which dataset is used? Crop Recommendation and PlantVillage/New Plant Diseases.
4. Why five-fold cross-validation? Stable estimates by testing several folds.
5. Why weighted precision/recall/F1? These account for class distribution while scoring multiple classes.
6. How are top-3 predictions obtained? Sort class probability estimates descending.
7. Why low-confidence handling? Avoid presenting uncertain diagnosis as fact.
8. How are uploads secured? Extension/type/Pillow verification, filename randomization and size limits.
9. How are passwords stored? Werkzeug salted password hashes.
10. Why parameterized SQLAlchemy? Prevent SQL injection.
11. How is MySQL data isolated by user? User ID filters are applied to dashboard and history.
12. Why transfer learning? Reuses ImageNet features and reduces CPU training data/time.
13. How is data augmentation used? Random flips, rotations, zoom and contrast.
14. Why early stopping? Prevent overfitting and stop when validation performance plateaus.
15. What are limitations? Requires real datasets, KVK review and controlled field validation.
