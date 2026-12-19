from pathlib import Path
from flask import Flask, render_template, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect
from sqlalchemy import text

from app.config import Config

DB = SQLAlchemy()
csrf = CSRFProtect()


def create_app(config_object=None):
    app = Flask(__name__, template_folder='templates', static_folder='static')
    app.config.from_object(config_object or Config)

    if app.config.get('TESTING'):
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'

    DB.init_app(app)
    csrf.init_app(app)

    from app.routes.main import main_bp
    from app.routes.api import api_bp
    app.register_blueprint(main_bp)
    app.register_blueprint(api_bp, url_prefix='/api')

    from app.models.entities import User, CropPrediction, DiseasePrediction, Disease, Crop

    @app.errorhandler(404)
    def not_found(error):
        return render_template('404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception('Unhandled server error')
        return render_template('500.html'), 500

    @app.errorhandler(413)
    def upload_too_large(error):
        return jsonify(status='error', data=None, message='Uploaded file exceeds 5 MB'), 413

    app.extensions['models'] = {}

    if app.config.get('TESTING'):
        with app.app_context():
            DB.create_all()

    with app.app_context():
        try:
            DB.session.execute(text('SELECT 1'))
        except Exception as exc:
            if not app.config.get('TESTING'):
                raise RuntimeError(f'MySQL database is unreachable: {exc}') from exc
            app.logger.warning('Test database is using SQLite or is unavailable: %s', exc)
            DB.create_all()

        model_dir = Path(app.config['CROP_MODEL_DIR'])
        crop_model_path = model_dir / 'crop_recommendation.joblib'
        disease_model_path = model_dir / 'plant_disease.keras'
        if crop_model_path.exists():
            import joblib
            app.extensions['models']['crop'] = joblib.load(crop_model_path)
        else:
            app.logger.warning('Crop model not found at %s', crop_model_path)
        if disease_model_path.exists():
            import tensorflow as tf
            app.extensions['models']['disease'] = tf.keras.models.load_model(disease_model_path)
        else:
            app.logger.warning('Disease model not found at %s', disease_model_path)

    return app
