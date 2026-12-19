import json
import sys
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, precision_score,
                             recall_score)
from sklearn.model_selection import train_test_split, cross_validate, StratifiedKFold
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'ml' / 'data' / 'Crop_recommendation.csv'
MODEL_DIR = BASE / 'ml' / 'saved_models'
REPORT_DIR = BASE / 'ml' / 'reports'


def main():
    if not DATA.exists():
        raise SystemExit(
            'STOP: real crop dataset missing. Download Atharva Ingle\'s '
            '"Crop Recommendation Dataset" as Crop_recommendation.csv and place it at '
            f'{DATA}'
        )

    df = pd.read_csv(DATA)
    required = {'N','P','K','temperature','humidity','ph','rainfall','label'}
    if set(df.columns) != required:
        raise SystemExit(f'Unexpected crop dataset columns: {list(df.columns)}')

    X = df[['N','P','K','temperature','humidity','ph','rainfall']]
    y = df['label']
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=42, stratify=y
    )

    models = {
        'random_forest': RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1),
        'decision_tree': DecisionTreeClassifier(random_state=42),
        'knn': Pipeline([('scale', StandardScaler()), ('model', KNeighborsClassifier(n_neighbors=5))]),
        'svm': Pipeline([('scale', StandardScaler()), ('model', SVC(probability=True, random_state=42))]),
        'naive_bayes': Pipeline([('scale', StandardScaler()), ('model', GaussianNB())]),
        'logistic_regression': Pipeline([('scale', StandardScaler()), ('model', LogisticRegression(max_iter=2000, random_state=42))]),
    }

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    rows = []
    fitted = {}
    for name, model in models.items():
        scores = cross_validate(model, X_train, y_train, cv=cv,
                                scoring={'accuracy':'accuracy','precision':'precision_weighted','recall':'recall_weighted','f1':'f1_weighted'})
        model.fit(X_train, y_train)
        preds = model.predict(X_test)
        row = {
            'model': name,
            'cv_accuracy': float(scores['test_accuracy'].mean()),
            'accuracy': float(accuracy_score(y_test, preds)),
            'precision': float(precision_score(y_test, preds, average='weighted', zero_division=0)),
            'recall': float(recall_score(y_test, preds, average='weighted', zero_division=0)),
            'f1': float(f1_score(y_test, preds, average='weighted', zero_division=0)),
        }
        rows.append(row)
        fitted[name] = model

    rows.sort(key=lambda r: r['accuracy'], reverse=True)
    best_name = rows[0]['model']
    best = fitted[best_name]
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(best, MODEL_DIR / 'crop_recommendation.joblib')

    feature_ranges = {}
    for column in X.columns:
        feature_ranges[column] = {'min': float(X[column].min()), 'max': float(X[column].max())}
    (MODEL_DIR / 'crop_ranges.json').write_text(json.dumps(feature_ranges, indent=2), encoding='utf-8')

    preds = best.predict(X_test)
    cm = confusion_matrix(y_test, preds, labels=sorted(y.unique()))
    plt.figure(figsize=(14,12))
    sns.heatmap(cm, annot=False, cmap='Greens', xticklabels=sorted(y.unique()), yticklabels=sorted(y.unique()))
    plt.xticks(rotation=90); plt.yticks(rotation=0)
    plt.title('Crop Recommendation Confusion Matrix')
    plt.tight_layout()
    plt.savefig(REPORT_DIR / 'crop_confusion_matrix.png', dpi=160)
    plt.close()

    report = pd.DataFrame(rows)
    report.to_csv(REPORT_DIR / 'crop_model_comparison.csv', index=False)
    report.plot(x='model', y=['accuracy','precision','recall','f1'], kind='bar', figsize=(12,7))
    plt.ylabel('Score'); plt.title('Crop Model Comparison'); plt.tight_layout()
    plt.savefig(REPORT_DIR / 'crop_model_comparison.png', dpi=160)
    plt.close()

    (REPORT_DIR / 'crop_evaluation.json').write_text(json.dumps({
        'best_model': best_name,
        'test_metrics': rows[0],
        'classification_report': classification_report(y_test, preds, output_dict=True, zero_division=0)
    }, indent=2), encoding='utf-8')

    print(json.dumps({'best_model': best_name, 'comparison': rows}, indent=2))


if __name__ == '__main__':
    main()
