# Architecture

```mermaid
flowchart TB
  Browser[Responsive Web Browser] --> App[Flask App Factory]
  App --> Auth[Authentication]
  App --> Crop[Crop Blueprint]
  App --> Disease[Disease Blueprint]
  App --> Dashboard[Dashboard API]
  App --> History[History API]
  Crop --> CropModel[(Joblib ML Model)]
  Disease --> CNN[(MobileNetV2 .keras)]
  App --> SQL[(MySQL 8)]
  SQL --> Users[users]
  SQL --> CropHistory[crop_predictions]
  SQL --> DiseaseHistory[disease_predictions]
  SQL --> Knowledge[diseases/crops]
```

# Data flow

```mermaid
sequenceDiagram
  participant User
  participant Flask
  participant Model
  participant MySQL
  User->>Flask: Submit crop inputs or leaf image
  Flask->>Flask: Validate and secure input
  Flask->>Model: Real inference
  Model-->>Flask: Top-3 probabilities
  Flask->>MySQL: Save prediction and confidence
  Flask-->>User: JSON and localized result
```

# ER diagram

```mermaid
erDiagram
  USERS ||--o{ CROP_PREDICTIONS : creates
  USERS ||--o{ DISEASE_PREDICTIONS : creates
  USERS { int id PK string email string password_hash }
  CROP_PREDICTIONS { int id PK int user_id FK float nitrogen float temperature string result float confidence datetime created_at }
  DISEASE_PREDICTIONS { int id PK int user_id FK string image_path string result float confidence datetime created_at }
  DISEASES { int id PK string class_name string crop string disease_name_en string disease_name_kn }
  CROPS { int id PK string name string name_kn }
```

# Use-case diagram

```mermaid
flowchart LR
  User((User)) --> Register[Register/Login]
  User --> Crop[Recommend Crop]
  User --> Detect[Detect Disease]
  User --> Library[Browse/Search Disease Library]
  User --> Dashboard[View Dashboard]
  User --> History[Search/Export/Delete History]
  User --> Language[Switch English/Kannada]
```
