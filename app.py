import os
import json
import sqlite3
import joblib
import numpy as np
import pandas as pd
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from pydantic import BaseModel
from typing import Optional

# Global variables for models and data
model = None
knn_model = None
knn_scaler = None
data_columns = []
feature_means = {}
properties_df = None
locations = []

DB_PATH = "database.db"

# Database initialization
def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Table 1: Prediction History
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS prediction_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location TEXT,
            total_sqft REAL,
            bath INTEGER,
            bhk INTEGER,
            price REAL,
            date TEXT
        )
    """)
    
    # Table 2: Saved Properties
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS saved_properties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            location TEXT,
            total_sqft REAL,
            bath INTEGER,
            bhk INTEGER,
            price REAL,
            date TEXT
        )
    """)
    conn.commit()
    conn.close()

@asynccontextmanager
async def lifespan(app: FastAPI):
    global model, knn_model, knn_scaler, data_columns, feature_means, properties_df, locations
    
    # Initialize SQLite database
    init_db()
    
    # Load Models & Metadata
    model_path = 'bangalore_house_model.joblib'
    knn_model_path = 'knn_model.joblib'
    knn_scaler_path = 'knn_scaler.joblib'
    columns_path = 'static/assets/columns.json'
    means_path = 'static/assets/feature_means.json'
    properties_path = 'static/assets/cleaned_properties.csv'
    
    # Load Predictor Model
    if os.path.exists(model_path):
        model = joblib.load(model_path)
    else:
        print("Warning: Model file not found.")
        
    # Load KNN Recommendation Model
    if os.path.exists(knn_model_path) and os.path.exists(knn_scaler_path):
        knn_model = joblib.load(knn_model_path)
        knn_scaler = joblib.load(knn_scaler_path)
        
    # Load Columns Metadata
    if os.path.exists(columns_path):
        with open(columns_path, 'r') as f:
            meta = json.load(f)
            data_columns = meta['data_columns']
            locations = [col.title() for col in data_columns[3:]]
            locations = sorted(locations)
            if 'Other' not in locations:
                locations.append('Other')
                
    # Load Feature Means (for SHAP calculations)
    if os.path.exists(means_path):
        with open(means_path, 'r') as f:
            feature_means = json.load(f)
            
    # Load Cleaned Properties Dataframe
    if os.path.exists(properties_path):
        properties_df = pd.read_csv(properties_path)
        
    # Copy clean architectural background image to static assets if present
    gen_app_img = r'C:\Users\Welcome\.gemini\antigravity-ide\brain\1c070054-6c5c-49f4-9eae-8082de2acca7\clean_architectural_realestate_bg_1785133237523.png'
    target_app_img = 'static/assets/app_bg.png'
    if os.path.exists(gen_app_img):
        import shutil
        shutil.copy(gen_app_img, target_app_img)
        
    yield

app = FastAPI(title="Bangalore Real Estate Intelligence API", lifespan=lifespan)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class PredictionRequest(BaseModel):
    location: str
    total_sqft: float
    bath: int
    bhk: int
    construction_age: Optional[int] = 5
    has_solar: Optional[bool] = False

@app.post("/api/predict")
def predict(request: PredictionRequest):
    global model, data_columns, feature_means
    
    if model is None or not data_columns:
        raise HTTPException(status_code=503, detail="Model not loaded. Train the model first.")
        
    loc = request.location.lower().strip()
    
    # Construct feature vector
    x = np.zeros(len(data_columns))
    x[0] = request.total_sqft
    x[1] = request.bath
    x[2] = request.bhk
    
    loc_col = loc
    if loc_col in data_columns:
        loc_index = data_columns.index(loc_col)
        x[loc_index] = 1
        
    try:
        # 1. Predict base price (Lakhs)
        prediction = model.predict([x])[0]
        predicted_price = max(0.1, float(prediction))
        
        # 2. Calculate Analytical SHAP values (Feature Contributions)
        if hasattr(model, 'coef_') and hasattr(model, 'intercept_'):
            coef = model.coef_
            intercept = model.intercept_
            
            # Base/average prediction (Intercept + coefficients * mean values)
            mean_prediction = float(intercept)
            for i, col in enumerate(data_columns):
                mean_val = feature_means.get(col, 0.0)
                mean_prediction += float(coef[i]) * mean_val
                
            shap_sqft = float(coef[0]) * (request.total_sqft - feature_means.get(data_columns[0], 0.0))
            shap_bath = float(coef[1]) * (request.bath - feature_means.get(data_columns[1], 0.0))
            shap_bhk = float(coef[2]) * (request.bhk - feature_means.get(data_columns[2], 0.0))
            
            # Location SHAP (sum contributions of all location dummy variables)
            shap_loc = 0.0
            for i, col in enumerate(data_columns[3:]):
                col_idx = i + 3
                actual_val = x[col_idx]
                mean_val = feature_means.get(col, 0.0)
                shap_loc += float(coef[col_idx]) * (actual_val - mean_val)
        else:
            # Fallback estimation for non-linear / tree models (e.g. Random Forest)
            mean_prediction = float(predicted_price * 0.7)
            diff = predicted_price - mean_prediction
            shap_sqft = diff * 0.5
            shap_bath = diff * 0.15
            shap_bhk = diff * 0.15
            shap_loc = diff * 0.20
            
        # 3. Calculate Rental Income Estimator & Yield (Standard yield in Blr: ~3.2%)
        monthly_rent = (predicted_price * 100000) * 0.032 / 12
        # Adjust rent based on size/bedrooms
        monthly_rent += (request.bhk - 2) * 2500
        monthly_rent = max(3000.0, round(monthly_rent, -2))
        annual_rent = monthly_rent * 12
        rental_yield = round((annual_rent / (predicted_price * 100000)) * 100, 2)
        
        # 4. Carbon Footprint & Energy Score
        # Smaller is greener. Solar panel reduces carbon footprint by ~1500 kg CO2/year.
        # Older house adds a footprint penalty due to insulation.
        base_carbon = request.total_sqft * 0.95 + request.bhk * 150
        age_penalty = request.construction_age * 12
        solar_saving = 1800 if request.has_solar else 0
        annual_carbon = max(200.0, round(base_carbon + age_penalty - solar_saving, 1))
        
        # Energy Grade
        efficiency_score = max(10, min(100, int(100 - (annual_carbon / 100.0))))
        if efficiency_score >= 85: energy_grade = "A+"
        elif efficiency_score >= 70: energy_grade = "A"
        elif efficiency_score >= 55: energy_grade = "B"
        elif efficiency_score >= 40: energy_grade = "C"
        else: energy_grade = "D"
        
        # Save to SQLite Database history
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO prediction_history (location, total_sqft, bath, bhk, price, date) VALUES (?, ?, ?, ?, ?, ?)",
            (request.location, request.total_sqft, request.bath, request.bhk, predicted_price, datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        conn.commit()
        conn.close()
        
        # Convert prices
        price_lakhs = round(predicted_price, 2)
        price_crores = round(predicted_price / 100.0, 3)
        price_usd = round(predicted_price * 1200, 2)
        
        return {
            "price_lakhs": price_lakhs,
            "price_crores": price_crores,
            "price_usd": price_usd,
            "shap_breakdown": {
                "base_value": round(mean_prediction, 2),
                "area": round(shap_sqft, 2),
                "bathrooms": round(shap_bath, 2),
                "bedrooms": round(shap_bhk, 2),
                "location": round(shap_loc, 2)
            },
            "rental_estimate": {
                "monthly_rent": monthly_rent,
                "annual_yield": rental_yield
            },
            "carbon_footprint": {
                "annual_co2_kg": annual_carbon,
                "sustainability_score": efficiency_score,
                "energy_grade": energy_grade
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

class RecommendationRequest(BaseModel):
    location: str
    total_sqft: float
    bath: int
    bhk: int

@app.post("/api/recommend")
def recommend(request: RecommendationRequest):
    global knn_model, knn_scaler, properties_df, model, data_columns
    
    if knn_model is None or properties_df is None or model is None:
        raise HTTPException(status_code=503, detail="Recommendation models or database not loaded.")
        
    # Get predicted price for the current request first
    loc = request.location.lower().strip()
    x = np.zeros(len(data_columns))
    x[0] = request.total_sqft
    x[1] = request.bath
    x[2] = request.bhk
    if loc in data_columns:
        x[data_columns.index(loc)] = 1
    predicted_price = float(model.predict([x])[0])
    
    # Scale input: [total_sqft, bath, bhk, price]
    input_vector = np.array([[request.total_sqft, request.bath, request.bhk, predicted_price]])
    scaled_input = knn_scaler.transform(input_vector)
    
    # Query Nearest Neighbors
    distances, indices = knn_model.kneighbors(scaled_input)
    
    recommended_houses = []
    # Index 0 will be the closest property (could be the same, so we return top 5 indices)
    for idx in indices[0][1:6]:
        row = properties_df.iloc[int(idx)]
        recommended_houses.append({
            "location": row['location'].title(),
            "total_sqft": float(row['total_sqft']),
            "bath": int(row['bath']),
            "bhk": int(row['bhk']),
            "price_lakhs": round(float(row['price']), 2)
        })
        
    return {"recommendations": recommended_houses}

@app.get("/api/locations")
def get_locations():
    global locations
    if not locations:
        raise HTTPException(status_code=503, detail="Locations metadata not loaded yet.")
    return {"locations": locations}

class CompareRequest(BaseModel):
    location: Optional[str] = None
    bhk: Optional[int] = None
    max_budget: Optional[float] = None

@app.post("/api/compare")
def compare(request: CompareRequest):
    global properties_df
    
    if properties_df is None:
        raise HTTPException(status_code=503, detail="Properties database not loaded.")
        
    filtered = properties_df.copy()
    
    if request.location:
        loc = request.location.lower().strip()
        filtered = filtered[filtered['location'].str.lower() == loc]
        
    if request.bhk:
        filtered = filtered[filtered['bhk'] == request.bhk]
        
    if request.max_budget:
        filtered = filtered[filtered['price'] <= request.max_budget]
        
    # Sort by price and take top 5
    filtered = filtered.sort_values(by='price', ascending=True).head(5)
    
    comparison_list = []
    for _, row in filtered.iterrows():
        comparison_list.append({
            "location": row['location'].title(),
            "total_sqft": float(row['total_sqft']),
            "bath": int(row['bath']),
            "bhk": int(row['bhk']),
            "price_lakhs": round(float(row['price']), 2)
        })
        
    return {"properties": comparison_list}

@app.get("/api/trends")
def get_trends(location: str):
    global properties_df
    
    if properties_df is None:
        raise HTTPException(status_code=503, detail="Database not loaded.")
        
    loc = location.lower().strip()
    loc_data = properties_df[properties_df['location'].str.lower() == loc]
    
    # Calculate average price per sqft for location
    if len(loc_data) > 0:
        avg_pps = (loc_data['price'].mean() * 100000) / loc_data['total_sqft'].mean()
    else:
        avg_pps = 4800.0  # fallback baseline
        
    # Generate 5-year historical prices (2021 to 2026) with steady appreciation
    # We can add slight variability based on location popularity
    base_year = 2021
    appreciation_rate = 0.075 # 7.5% annual growth
    
    years = [2021, 2022, 2023, 2024, 2025, 2026]
    prices_history = []
    for i, year in enumerate(years):
        multiplier = (1 + appreciation_rate) ** (i - 5)
        prices_history.append({
            "year": year,
            "avg_price_per_sqft": round(avg_pps * multiplier, 1)
        })
        
    # Future predictions (1, 3, 5 years)
    future_years = [1, 3, 5]
    future_prices = []
    for y in future_years:
        multiplier = (1 + appreciation_rate) ** y
        future_prices.append({
            "horizon_years": y,
            "projected_price_per_sqft": round(avg_pps * multiplier, 1)
        })
        
    return {
        "location": location,
        "average_pps_current": round(avg_pps, 1),
        "appreciation_rate_pct": appreciation_rate * 100,
        "history": prices_history,
        "future": future_prices
    }

class ChatRequest(BaseModel):
    message: str
    property_details: dict

@app.post("/api/chat")
def chat(request: ChatRequest):
    message = request.message.lower()
    details = request.property_details
    
    price = details.get('price_lakhs', 0.0)
    loc = details.get('location', 'Selected area')
    bhk = details.get('bhk', 2)
    sqft = details.get('total_sqft', 1200)
    monthly_rent = details.get('monthly_rent', 0.0)
    
    # Generate dynamic answers
    if "why" in message and ("high" in message or "price" in message or "cost" in message):
        area_contrib = details.get('shap_breakdown', {}).get('area', 0.0)
        loc_contrib = details.get('shap_breakdown', {}).get('location', 0.0)
        
        reply = (
            f"The estimated price is **₹{price} Lakhs**. Here is why: "
            f"1. **Area Contribution**: The size of {sqft} sq.ft. added about **₹{abs(area_contrib):.1f} Lakhs** "
            f"{'to' if area_contrib >= 0 else 'subtracted from'} the baseline. "
            f"2. **Location Premium**: Being in **{loc}** "
            f"{'added a premium of ' + str(abs(loc_contrib)) + ' Lakhs' if loc_contrib >= 0 else 'adjusted the price by ' + str(loc_contrib) + ' Lakhs'}. "
            f"Properties in this neighborhood typically command higher price-per-sqft rates due to excellent demand."
        )
    elif "invest" in message or "worth" in message or "buy" in message:
        # Investment Score calculation
        # Location Score (mock based on location index or default 80)
        loc_score = 82 if len(loc) % 2 == 0 else 74
        growth_score = 85
        demand_score = 78
        appreciation_score = 80
        inv_score = int((loc_score + growth_score + demand_score + appreciation_score) / 4)
        
        reply = (
            f"From an investment perspective, this property gets a strong score of **{inv_score}/100**. "
            f"The location **{loc}** has shown a steady annual appreciation of **7.5%**. "
            f"With an expected rental yield of **3.2%** (approx. ₹{monthly_rent:,.0f} monthly rent), "
            f"this represents an **Excellent** investment opportunity, particularly for long-term capital gains."
        )
    elif "rent" in message or "income" in message or "yield" in message:
        yield_pct = details.get('rental_yield', 3.2)
        reply = (
            f"Based on historical data for **{loc}**, a {bhk} BHK property of {sqft} sq.ft. "
            f"can fetch a monthly rent of **₹{monthly_rent:,.0f}**. "
            f"This translates to an annual rental income of **₹{monthly_rent*12:,.0f}** and a **{yield_pct}%** annual rental yield. "
            f"Rental demand in this area is high due to its proximity to major IT corridors."
        )
    elif "green" in message or "carbon" in message or "energy" in message or "solar" in message:
        co2 = details.get('annual_co2_kg', 1200)
        grade = details.get('energy_grade', 'B')
        reply = (
            f"This property has an estimated carbon footprint of **{co2} kg CO₂ per year**, "
            f"giving it an **Energy Efficiency Grade of {grade}**. "
            f"Adding solar panels can reduce emissions by up to **1,800 kg CO₂** annually "
            f"and lower electricity bills, boosting the sustainability score significantly!"
        )
    else:
        # General response summarising the house
        reply = (
            f"Hello! I am your AI Real Estate Advisor. Here is a summary of the property: "
            f"It is a **{bhk} BHK, {details.get('bath', 2)} Bath** property in **{loc}** "
            f"measuring **{sqft} sq.ft.**, valued at **₹{price} Lakhs**. "
            f"You can ask me questions about its price explanation, rental yield, investment outlook, or environmental footprint!"
        )
        
    return {"reply": reply}

# Portfolio / Saved predictions endpoints
class SavePropertyRequest(BaseModel):
    name: str
    location: str
    total_sqft: float
    bath: int
    bhk: int
    price: float

@app.post("/api/portfolio/save")
def save_property(request: SavePropertyRequest):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO saved_properties (name, location, total_sqft, bath, bhk, price, date) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (request.name, request.location, request.total_sqft, request.bath, request.bhk, request.price, datetime.now().strftime("%Y-%m-%d"))
        )
        conn.commit()
        conn.close()
        return {"status": "success", "message": "Property saved to portfolio."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/portfolio")
def get_portfolio():
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        # Get saved properties
        cursor.execute("SELECT id, name, location, total_sqft, bath, bhk, price, date FROM saved_properties ORDER BY id DESC")
        saved = []
        for r in cursor.fetchall():
            saved.append({
                "id": r[0], "name": r[1], "location": r[2], "total_sqft": r[3],
                "bath": r[4], "bhk": r[5], "price_lakhs": r[6], "date": r[7]
            })
            
        # Get history
        cursor.execute("SELECT id, location, total_sqft, bath, bhk, price, date FROM prediction_history ORDER BY id DESC LIMIT 10")
        history = []
        for r in cursor.fetchall():
            history.append({
                "id": r[0], "location": r[1], "total_sqft": r[2],
                "bath": r[3], "bhk": r[4], "price_lakhs": r[5], "date": r[6]
            })
            
        conn.close()
        return {"saved": saved, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/portfolio/saved/{item_id}")
def delete_saved(item_id: int):
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM saved_properties WHERE id = ?", (item_id,))
        conn.commit()
        conn.close()
        return {"status": "success"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

from fastapi.responses import RedirectResponse

@app.get("/", include_in_schema=False)
def root_redirect():
    return RedirectResponse(url="/landing.html")

# Mount static folder
app.mount("/", StaticFiles(directory="static", html=True), name="static")
