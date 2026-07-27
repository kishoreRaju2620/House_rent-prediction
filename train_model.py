import os
import json
import urllib.request
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LinearRegression, Lasso
from sklearn.ensemble import RandomForestRegressor
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import MinMaxScaler
import joblib
import matplotlib.pyplot as plt
import seaborn as sns

# Ensure directory structure exists
os.makedirs('static/assets', exist_ok=True)

# 1. Load the data
print("Fetching Bengaluru House Data...")
DATA_URL = "https://raw.githubusercontent.com/satishgunjal/House-Price-Prediction-Project/master/Bengaluru_House_Data.csv"
dataset_path = "Bengaluru_House_Data.csv"

if not os.path.exists(dataset_path):
    urllib.request.urlretrieve(DATA_URL, dataset_path)
    print("Dataset downloaded successfully.")
else:
    print("Dataset already exists locally.")

df = pd.read_csv(dataset_path)
print(f"Loaded dataset: {df.shape[0]} rows, {df.shape[1]} columns")

# 2. Data Cleaning
print("Cleaning data...")
df2 = df.drop(['area_type', 'society', 'balcony', 'availability'], axis='columns')
df3 = df2.dropna()
print(f"After dropping NaNs: {df3.shape[0]} rows")

def convert_size_to_bhk(x):
    tokens = str(x).split(' ')
    try:
        return int(tokens[0])
    except:
        return None

df3 = df3.copy()
df3['bhk'] = df3['size'].apply(convert_size_to_bhk)
df3 = df3.dropna(subset=['bhk'])
df3['bhk'] = df3['bhk'].astype(int)

def convert_sqft_to_num(x):
    tokens = str(x).split('-')
    if len(tokens) == 2:
        try:
            return (float(tokens[0]) + float(tokens[1])) / 2.0
        except:
            return None
    try:
        return float(x)
    except:
        return None

df4 = df3.copy()
df4['total_sqft'] = df4['total_sqft'].apply(convert_sqft_to_num)
df4 = df4.dropna(subset=['total_sqft'])
print(f"After cleaning sqft: {df4.shape[0]} rows")

df5 = df4.copy()
df5['price_per_sqft'] = (df5['price'] * 100000) / df5['total_sqft']
df5['location'] = df5['location'].apply(lambda x: x.strip())
location_stats = df5.groupby('location')['location'].agg('count').sort_values(ascending=False)

location_stats_less_than_10 = location_stats[location_stats <= 10]
df5['location'] = df5['location'].apply(lambda x: 'other' if x in location_stats_less_than_10 else x)
print(f"Number of unique locations: {len(df5['location'].unique())}")

# 3. Outlier Removal
print("Removing outliers...")
df6 = df5[~(df5.total_sqft / df5.bhk < 300)]
print(f"After BHK sqft outlier removal: {df6.shape[0]} rows")

def remove_pps_outliers(df):
    df_out = pd.DataFrame()
    for key, subdf in df.groupby('location'):
        m = np.mean(subdf.price_per_sqft)
        st = np.std(subdf.price_per_sqft)
        reduced_df = subdf[(subdf.price_per_sqft > (m - st)) & (subdf.price_per_sqft <= (m + st))]
        df_out = pd.concat([df_out, reduced_df], ignore_index=True)
    return df_out

df7 = remove_pps_outliers(df6)
print(f"After price-per-sqft outlier removal: {df7.shape[0]} rows")

df8 = df7[df7.bath < df7.bhk + 2]
print(f"After bathroom outlier removal: {df8.shape[0]} rows")

# Drop columns no longer needed for training, but keep clean dataset for frontend
df9 = df8.drop(['size', 'price_per_sqft'], axis='columns')

# Save Cleaned Properties Database (used for filters, KNN Recommendations, and location trends)
properties_csv_path = 'static/assets/cleaned_properties.csv'
df9.to_csv(properties_csv_path, index=False)
print(f"Saved cleaned property database to {properties_csv_path}.")

# 4. Feature Encoding
print("Encoding locations...")
dummies = pd.get_dummies(df9.location, dtype=int)
df10 = pd.concat([df9, dummies.drop('other', axis='columns')], axis='columns')
df10 = df10.drop('location', axis='columns')

X = df10.drop('price', axis='columns')
y = df10.price

print(f"Features shape: {X.shape}")

# Save columns list
columns = {
    'data_columns': [col.lower() for col in X.columns]
}
with open("static/assets/columns.json", "w") as f:
    json.dump(columns, f)

# Save feature averages (E[X_i]) for analytical SHAP calculation
feature_means = X.mean().to_dict()
with open("static/assets/feature_means.json", "w") as f:
    json.dump(feature_means, f, indent=4)
print("Saved feature_means.json.")

# 5. Train KNN Model (for Property Recommendations)
print("Training KNN model for property recommendations...")
recomm_features = df9[['total_sqft', 'bath', 'bhk', 'price']].copy()
knn_scaler = MinMaxScaler()
scaled_recomm = knn_scaler.fit_transform(recomm_features)

knn_model = NearestNeighbors(n_neighbors=6, metric='euclidean')
knn_model.fit(scaled_recomm)

joblib.dump(knn_model, 'knn_model.joblib')
joblib.dump(knn_scaler, 'knn_scaler.joblib')
print("KNN model and scaler saved.")

# 6. Train Prediction Models
print("Training prediction models...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

models = {
    'LinearRegression': LinearRegression(),
    'Lasso': Lasso(alpha=0.1),
    'RandomForest': RandomForestRegressor(n_estimators=100, random_state=42)
}

results = {}
best_score = -1
best_model_name = ""
best_model = None

for name, model in models.items():
    print(f"Training {name}...")
    model.fit(X_train, y_train)
    score = model.score(X_test, y_test)
    print(f"{name} R^2 Score: {score:.4f}")
    results[name] = score
    if score > best_score:
        best_score = score
        best_model_name = name
        best_model = model

print(f"\nBest Model: {best_model_name} with score: {best_score:.4f}")

# Save the best model
joblib.dump(best_model, 'bangalore_house_model.joblib')
print("Model saved to 'bangalore_house_model.joblib'")

# Export metrics
metrics = {
    'best_model': best_model_name,
    'r2_score': float(best_score),
    'model_scores': {name: float(score) for name, score in results.items()},
    'total_samples': int(df9.shape[0])
}
with open("static/assets/metrics.json", "w") as f:
    json.dump(metrics, f, indent=4)

# 7. Generate Diagnostic Plots
print("Generating evaluation plots...")
plt.style.use('dark_background')

# Plot 1: Model Comparison Chart
plt.figure(figsize=(8, 5))
colors = ['#c5a059' if name != best_model_name else '#d4af37' for name in results.keys()]
sns.barplot(x=list(results.keys()), y=list(results.values()), palette=colors)
plt.title('Model R² Performance Comparison', fontsize=14, color='#ffffff', pad=15)
plt.ylabel('R² Score', fontsize=12)
plt.ylim(0, 1.0)
for i, val in enumerate(results.values()):
    plt.text(i, val + 0.02, f"{val:.4f}", ha='center', fontweight='bold', color='#ffffff')
plt.tight_layout()
plt.savefig('static/assets/model_comparison.png', dpi=150)
plt.close()

# Plot 2: Actual vs Predicted Prices (for best model)
y_pred = best_model.predict(X_test)
plt.figure(figsize=(8, 5))
plt.scatter(y_test, y_pred, alpha=0.4, color='#d4af37')
max_val = max(max(y_test), max(y_pred))
plt.plot([0, max_val], [0, max_val], color='#f43f5e', linestyle='--', linewidth=2)
plt.title(f'Actual vs Predicted Prices ({best_model_name})', fontsize=14, pad=15)
plt.xlabel('Actual Price (Lakhs)', fontsize=12)
plt.ylabel('Predicted Price (Lakhs)', fontsize=12)
plt.tight_layout()
plt.savefig('static/assets/prediction_scatter.png', dpi=150)
plt.close()

# Plot 3: Feature Importance (Random Forest)
if 'RandomForest' in models:
    rf = models['RandomForest']
    importances = rf.feature_importances_
    feature_names = X.columns
    forest_importances = pd.Series(importances, index=feature_names)
    top_10 = forest_importances.sort_values(ascending=False).head(10)
    
    plt.figure(figsize=(8, 5))
    top_10.plot(kind='barh', color='#c5a059')
    plt.gca().invert_yaxis()
    plt.title('Top 10 Feature Importances (Random Forest)', fontsize=14, pad=15)
    plt.xlabel('Importance Value', fontsize=12)
    plt.tight_layout()
    plt.savefig('static/assets/feature_importance.png', dpi=150)
    plt.close()

print("Model training pipeline finished successfully!")
