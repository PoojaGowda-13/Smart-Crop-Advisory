CREATE DATABASE IF NOT EXISTS smart_crop_advisory CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_crop_advisory;

CREATE TABLE IF NOT EXISTS users (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(255) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  google_id VARCHAR(255) NULL UNIQUE,
  auth_provider VARCHAR(30) NOT NULL DEFAULT 'local',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_users_email (email)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS crops (
  id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL UNIQUE,
  name_kn VARCHAR(100) NOT NULL,
  season_en VARCHAR(255) NOT NULL,
  season_kn VARCHAR(255) NOT NULL,
  soil_en VARCHAR(255) NOT NULL,
  soil_kn VARCHAR(255) NOT NULL,
  water_en VARCHAR(255) NOT NULL,
  water_kn VARCHAR(255) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS diseases (
  id INT AUTO_INCREMENT PRIMARY KEY,
  class_name VARCHAR(255) NOT NULL UNIQUE,
  crop VARCHAR(100) NOT NULL,
  disease_name_en VARCHAR(255) NOT NULL,
  disease_name_kn VARCHAR(255) NOT NULL,
  symptoms_en TEXT NOT NULL,
  symptoms_kn TEXT NOT NULL,
  causes_en TEXT NOT NULL,
  causes_kn TEXT NOT NULL,
  prevention_en TEXT NOT NULL,
  prevention_kn TEXT NOT NULL,
  organic_en TEXT NOT NULL,
  organic_kn TEXT NOT NULL,
  chemical_en TEXT NOT NULL,
  chemical_kn TEXT NOT NULL,
  severity VARCHAR(20) NOT NULL,
  INDEX idx_disease_class (class_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS crop_predictions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  nitrogen FLOAT NOT NULL,
  phosphorus FLOAT NOT NULL,
  potassium FLOAT NOT NULL,
  temperature FLOAT NOT NULL,
  humidity FLOAT NOT NULL,
  ph FLOAT NOT NULL,
  rainfall FLOAT NOT NULL,
  result VARCHAR(100) NOT NULL,
  confidence FLOAT NOT NULL,
  top3_json JSON NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_crop_user (user_id),
  INDEX idx_crop_result (result),
  INDEX idx_crop_created (created_at),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS disease_predictions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  image_path VARCHAR(500) NOT NULL,
  result VARCHAR(255) NOT NULL,
  confidence FLOAT NOT NULL,
  top3_json JSON NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_disease_user (user_id),
  INDEX idx_disease_result (result),
  INDEX idx_disease_created (created_at),
  FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB;
