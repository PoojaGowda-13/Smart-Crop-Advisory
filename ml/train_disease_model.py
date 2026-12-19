import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from sklearn.metrics import classification_report, confusion_matrix
from tensorflow.keras.applications import MobileNetV2
from tensorflow.keras.callbacks import EarlyStopping, ReduceLROnPlateau
from tensorflow.keras.layers import Dense, Dropout, GlobalAveragePooling2D
from tensorflow.keras.models import Model

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / 'ml' / 'data' / 'PlantVillage'
MODEL_DIR = BASE / 'ml' / 'saved_models'
REPORT_DIR = BASE / 'ml' / 'reports'
IMG_SIZE = (224, 224)
BATCH_SIZE = 32
SEED = 42


def find_dataset_root():
    candidates = [DATA / 'PlantVillage', DATA / 'train', DATA]
    for candidate in candidates:
        if candidate.exists():
            class_dirs = [p for p in candidate.iterdir() if p.is_dir()]
            if len(class_dirs) == 38:
                image_count = sum(
                    sum(1 for f in p.iterdir() if f.suffix.lower() in {'.jpg','.jpeg','.png'})
                    for p in class_dirs
                )
                if image_count > 0:
                    return candidate
    return None


def main():
    root = find_dataset_root()
    if root is None:
        raise SystemExit(
            'STOP: a complete real 38-class PlantVillage dataset was not found. '
            'Download the full New Plant Diseases Dataset (Augmented) or original '
            'PlantVillage and extract class folders under '
            f'{DATA}. The downloaded folder currently has fewer than 38 class folders.'
        )

    train_ds = tf.keras.utils.image_dataset_from_directory(
        root, validation_split=0.2, subset='training', seed=SEED,
        image_size=IMG_SIZE, batch_size=BATCH_SIZE
    )
    val_ds = tf.keras.utils.image_dataset_from_directory(
        root, validation_split=0.2, subset='validation', seed=SEED,
        image_size=IMG_SIZE, batch_size=BATCH_SIZE
    )
    class_names = train_ds.class_names

    augmentation = tf.keras.Sequential([
        tf.keras.layers.RandomFlip('horizontal'),
        tf.keras.layers.RandomRotation(0.12),
        tf.keras.layers.RandomZoom(0.15),
        tf.keras.layers.RandomContrast(0.15),
    ])

    base = MobileNetV2(weights='imagenet', include_top=False, input_shape=(224,224,3))
    base.trainable = False
    inputs = tf.keras.Input(shape=(224,224,3))
    x = augmentation(inputs)
    x = tf.keras.applications.mobilenet_v2.preprocess_input(x)
    x = base(x, training=False)
    x = GlobalAveragePooling2D()(x)
    x = Dropout(0.3)(x)
    outputs = Dense(len(class_names), activation='softmax')(x)
    model = Model(inputs, outputs)
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
                  loss='sparse_categorical_crossentropy', metrics=['accuracy'])

    callbacks = [
        EarlyStopping(monitor='val_accuracy', patience=5, restore_best_weights=True),
        ReduceLROnPlateau(monitor='val_loss', factor=0.3, patience=2, min_lr=1e-7),
    ]
    history = model.fit(train_ds, validation_data=val_ds, epochs=20, callbacks=callbacks)

    base.trainable = True
    for layer in base.layers[:-40]:
        layer.trainable = False
    model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=1e-5),
                  loss='sparse_categorical_crossentropy', metrics=['accuracy'])
    history2 = model.fit(train_ds, validation_data=val_ds, epochs=15, callbacks=callbacks)

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    model.save(MODEL_DIR / 'plant_disease.keras')
    (MODEL_DIR / 'disease_classes.json').write_text(
        json.dumps({str(i): name for i, name in enumerate(class_names)}, indent=2),
        encoding='utf-8'
    )

    acc = history.history['accuracy'] + history2.history['accuracy']
    val_acc = history.history['val_accuracy'] + history2.history['val_accuracy']
    loss = history.history['loss'] + history2.history['loss']
    val_loss = history.history['val_loss'] + history2.history['val_loss']
    plt.figure(figsize=(12,5))
    plt.subplot(1,2,1); plt.plot(acc); plt.plot(val_acc); plt.title('Accuracy'); plt.legend(['train','validation'])
    plt.subplot(1,2,2); plt.plot(loss); plt.plot(val_loss); plt.title('Loss'); plt.legend(['train','validation'])
    plt.tight_layout(); plt.savefig(REPORT_DIR / 'disease_training_curves.png', dpi=160); plt.close()

    y_true, y_pred = [], []
    for images, labels in val_ds:
        probs = model.predict(images, verbose=0)
        y_true.extend(labels.numpy().tolist())
        y_pred.extend(np.argmax(probs, axis=1).tolist())

    cm = confusion_matrix(y_true, y_pred)
    plt.figure(figsize=(16,14)); plt.imshow(cm, cmap='Greens'); plt.title('Disease Confusion Matrix')
    plt.xticks(range(len(class_names)), class_names, rotation=90); plt.yticks(range(len(class_names)), class_names)
    plt.tight_layout(); plt.savefig(REPORT_DIR / 'disease_confusion_matrix.png', dpi=160); plt.close()

    report = classification_report(y_true, y_pred, target_names=class_names, output_dict=True, zero_division=0)
    (REPORT_DIR / 'disease_classification_report.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({'classes': len(class_names), 'class_names': class_names,
                      'validation_accuracy': float(report['accuracy'])}, indent=2))


if __name__ == '__main__':
    main()
