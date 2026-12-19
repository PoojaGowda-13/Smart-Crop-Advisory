from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app import DB


class User(DB.Model):
    __tablename__ = 'users'
    id = DB.Column(DB.Integer, primary_key=True)
    name = DB.Column(DB.String(100), nullable=False)
    email = DB.Column(DB.String(255), unique=True, nullable=False, index=True)
    password_hash = DB.Column(DB.String(255), nullable=False)
    google_id = DB.Column(DB.String(255), unique=True, nullable=True, index=True)
    auth_provider = DB.Column(DB.String(30), nullable=False, default='local')
    created_at = DB.Column(DB.DateTime, nullable=False, default=datetime.utcnow)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Crop(DB.Model):
    __tablename__ = 'crops'
    id = DB.Column(DB.Integer, primary_key=True)
    name = DB.Column(DB.String(100), unique=True, nullable=False)
    name_kn = DB.Column(DB.String(100), nullable=False)
    season_en = DB.Column(DB.String(255), nullable=False)
    season_kn = DB.Column(DB.String(255), nullable=False)
    soil_en = DB.Column(DB.String(255), nullable=False)
    soil_kn = DB.Column(DB.String(255), nullable=False)
    water_en = DB.Column(DB.String(255), nullable=False)
    water_kn = DB.Column(DB.String(255), nullable=False)


class Disease(DB.Model):
    __tablename__ = 'diseases'
    id = DB.Column(DB.Integer, primary_key=True)
    class_name = DB.Column(DB.String(255), unique=True, nullable=False, index=True)
    crop = DB.Column(DB.String(100), nullable=False)
    disease_name_en = DB.Column(DB.String(255), nullable=False)
    disease_name_kn = DB.Column(DB.String(255), nullable=False)
    symptoms_en = DB.Column(DB.Text, nullable=False)
    symptoms_kn = DB.Column(DB.Text, nullable=False)
    causes_en = DB.Column(DB.Text, nullable=False)
    causes_kn = DB.Column(DB.Text, nullable=False)
    prevention_en = DB.Column(DB.Text, nullable=False)
    prevention_kn = DB.Column(DB.Text, nullable=False)
    organic_en = DB.Column(DB.Text, nullable=False)
    organic_kn = DB.Column(DB.Text, nullable=False)
    chemical_en = DB.Column(DB.Text, nullable=False)
    chemical_kn = DB.Column(DB.Text, nullable=False)
    severity = DB.Column(DB.String(20), nullable=False)


class CropPrediction(DB.Model):
    __tablename__ = 'crop_predictions'
    id = DB.Column(DB.Integer, primary_key=True)
    user_id = DB.Column(DB.Integer, DB.ForeignKey('users.id', ondelete='CASCADE'), nullable=True, index=True)
    nitrogen = DB.Column(DB.Float, nullable=False)
    phosphorus = DB.Column(DB.Float, nullable=False)
    potassium = DB.Column(DB.Float, nullable=False)
    temperature = DB.Column(DB.Float, nullable=False)
    humidity = DB.Column(DB.Float, nullable=False)
    ph = DB.Column(DB.Float, nullable=False)
    rainfall = DB.Column(DB.Float, nullable=False)
    result = DB.Column(DB.String(100), nullable=False, index=True)
    confidence = DB.Column(DB.Float, nullable=False)
    top3_json = DB.Column(DB.JSON, nullable=False)
    created_at = DB.Column(DB.DateTime, nullable=False, default=datetime.utcnow, index=True)


class DiseasePrediction(DB.Model):
    __tablename__ = 'disease_predictions'
    id = DB.Column(DB.Integer, primary_key=True)
    user_id = DB.Column(DB.Integer, DB.ForeignKey('users.id', ondelete='CASCADE'), nullable=True, index=True)
    image_path = DB.Column(DB.String(500), nullable=False)
    result = DB.Column(DB.String(255), nullable=False, index=True)
    confidence = DB.Column(DB.Float, nullable=False)
    top3_json = DB.Column(DB.JSON, nullable=False)
    created_at = DB.Column(DB.DateTime, nullable=False, default=datetime.utcnow, index=True)
