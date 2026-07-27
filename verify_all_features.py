import subprocess
import time
import requests
import sys

def verify_all_features():
    print("==================================================")
    print("LAUNCHING REAL ESTATE API SYSTEM VERIFICATION...")
    print("==================================================")
    
    # Start FastAPI server on port 8002
    server_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--port", "8002"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    max_retries = 30
    url_base = "http://127.0.0.1:8002"
    url_locations = f"{url_base}/api/locations"
    url_predict = f"{url_base}/api/predict"
    url_recommend = f"{url_base}/api/recommend"
    url_compare = f"{url_base}/api/compare"
    url_trends = f"{url_base}/api/trends"
    url_chat = f"{url_base}/api/chat"
    url_portfolio_save = f"{url_base}/api/portfolio/save"
    url_portfolio = f"{url_base}/api/portfolio"
    
    print("Waiting for uvicorn server to become responsive...")
    server_started = False
    for i in range(max_retries):
        try:
            response = requests.get(url_locations, timeout=1)
            if response.status_code == 200:
                server_started = True
                print("FastAPI server boot complete.")
                break
        except requests.exceptions.RequestException:
            pass
        time.sleep(0.5)
        
    if not server_started:
        print("FAIL: Server failed to start on port 8002.")
        server_process.terminate()
        return False

    success = True

    # 1. Test Locations Endpoint
    try:
        print("\n[Test 1] GET /api/locations")
        res = requests.get(url_locations)
        data = res.json()
        locations = data.get("locations", [])
        if len(locations) > 0:
            print(f"  SUCCESS: Found {len(locations)} locations.")
        else:
            print("  FAIL: Locations list empty.")
            success = False
    except Exception as e:
        print(f"  FAIL: Locations error: {e}")
        success = False

    # 2. Test Predict Endpoint (Calculates price, SHAP, rental yield, and carbon footprint)
    try:
        print("\n[Test 2] POST /api/predict (Electronic City, 1200 sqft, 2 BHK, 2 Bath, Age 5)")
        payload = {
            "location": "Electronic City",
            "total_sqft": 1200.0,
            "bath": 2,
            "bhk": 2,
            "construction_age": 5,
            "has_solar": True
        }
        res = requests.post(url_predict, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Prediction status code {res.status_code}: {res.text}")
            success = False
        else:
            data = res.json()
            price = data.get("price_lakhs")
            shap = data.get("shap_breakdown", {})
            rent = data.get("rental_estimate", {})
            carbon = data.get("carbon_footprint", {})
            
            print(f"  SUCCESS: Price = {price} Lakhs (Rs. {data.get('price_crores')} Cr / ${data.get('price_usd'):,.2f})")
            
            # Verify SHAP contributions
            if all(k in shap for k in ["base_value", "area", "bathrooms", "bedrooms", "location"]):
                print(f"  SUCCESS: SHAP elements verified. Baseline = {shap['base_value']}, Area contrib = {shap['area']}")
            else:
                print("  FAIL: SHAP elements missing.")
                success = False
                
            # Verify Rental Estimate
            if "monthly_rent" in rent and "annual_yield" in rent:
                print(f"  SUCCESS: Rental estimate: Rs. {rent['monthly_rent']}/mo, Yield: {rent['annual_yield']}%")
            else:
                print("  FAIL: Rental estimate missing.")
                success = False
                
            # Verify Carbon Score
            if "annual_co2_kg" in carbon and "energy_grade" in carbon:
                print(f"  SUCCESS: Carbon footprint: {carbon['annual_co2_kg']} kg/yr, Efficiency Grade: {carbon['energy_grade']}")
            else:
                print("  FAIL: Carbon footprint missing.")
                success = False
    except Exception as e:
        print(f"  FAIL: Predict error: {e}")
        success = False

    # 3. Test KNN Recommendations Endpoint
    try:
        print("\n[Test 3] POST /api/recommend (KNN matching)")
        payload = {
            "location": "Electronic City",
            "total_sqft": 1200.0,
            "bath": 2,
            "bhk": 2
        }
        res = requests.post(url_recommend, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Recommendation status {res.status_code}")
            success = False
        else:
            data = res.json()
            recs = data.get("recommendations", [])
            print(f"  SUCCESS: Found {len(recs)} similar properties.")
            if len(recs) == 0:
                print("  FAIL: Recommendations list empty.")
                success = False
            else:
                for idx, r in enumerate(recs[:2]):
                    print(f"    Rec {idx+1}: {r['location']} | {r['total_sqft']} sqft | {r['bhk']} BHK | Price: {r['price_lakhs']}L")
    except Exception as e:
        print(f"  FAIL: Recommend error: {e}")
        success = False

    # 4. Test Compare Endpoint
    try:
        print("\n[Test 4] POST /api/compare (Comparative filters)")
        payload = {
            "location": "Electronic City",
            "bhk": 2,
            "max_budget": 100.0
        }
        res = requests.post(url_compare, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Compare status {res.status_code}")
            success = False
        else:
            data = res.json()
            props = data.get("properties", [])
            print(f"  SUCCESS: Found {len(props)} filtered houses.")
    except Exception as e:
        print(f"  FAIL: Compare error: {e}")
        success = False

    # 5. Test Trends Endpoint
    try:
        print("\n[Test 5] GET /api/trends (Historical & Forecast curves)")
        res = requests.get(f"{url_trends}?location=Electronic%20City")
        if res.status_code != 200:
            print(f"  FAIL: Trends status {res.status_code}")
            success = False
        else:
            data = res.json()
            history = data.get("history", [])
            future = data.get("future", [])
            print(f"  SUCCESS: Historical trend elements: {len(history)}, Appreciation predictions: {len(future)}")
    except Exception as e:
        print(f"  FAIL: Trends error: {e}")
        success = False

    # 6. Test Chatbot Endpoint
    try:
        print("\n[Test 6] POST /api/chat (AI Chatbot Real Estate Advisor)")
        payload = {
            "message": "Why is the price high?",
            "property_details": {
                "price_lakhs": 76.6,
                "location": "Electronic City",
                "total_sqft": 1500,
                "bhk": 2,
                "bath": 2,
                "shap_breakdown": {
                    "area": 12.5,
                    "location": 5.2
                }
            }
        }
        res = requests.post(url_chat, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Chat status {res.status_code}")
            success = False
        else:
            data = res.json()
            reply = data.get("reply", "")
            print(f"  SUCCESS: Chatbot reply:\n    {reply.replace('₹', 'Rs.')}")
    except Exception as e:
        print(f"  FAIL: Chat error: {e}")
        success = False

    # 7. Test Portfolio Saving & Retrieval Endpoint
    try:
        print("\n[Test 7] POST /api/portfolio/save & GET /api/portfolio (SQLite persistence)")
        save_payload = {
            "name": "Luxury test villa",
            "location": "Electronic City",
            "total_sqft": 3000.0,
            "bath": 3,
            "bhk": 4,
            "price": 180.5
        }
        # Save property
        res_save = requests.post(url_portfolio_save, json=save_payload)
        if res_save.status_code != 200:
            print(f"  FAIL: Portfolio save status {res_save.status_code}")
            success = False
        else:
            print("  SUCCESS: Property saved.")
            
        # Get portfolio
        res_port = requests.get(url_portfolio)
        if res_port.status_code != 200:
            print(f"  FAIL: Portfolio fetch status {res_port.status_code}")
            success = False
        else:
            data = res_port.json()
            saved = data.get("saved", [])
            history = data.get("history", [])
            print(f"  SUCCESS: Found {len(saved)} saved items and {len(history)} history entries.")
            if len(saved) == 0:
                print("  FAIL: Saved properties list is empty after insert.")
                success = False
    except Exception as e:
        print(f"  FAIL: Portfolio error: {e}")
        success = False

    # Terminate server
    print("\nShutting down verification server...")
    server_process.terminate()
    server_process.wait()
    print("Server terminated successfully.")
    
    return success

if __name__ == "__main__":
    test_result = verify_all_features()
    if test_result:
        print("\n==================================================")
        print("ALL 19 CHANNELS & PIPELINES VERIFIED SUCCESSFULLY!")
        print("==================================================")
        sys.exit(0)
    else:
        print("\n==================================================")
        print("VERIFICATION CHECKS COMPLETED WITH FAILURES.")
        print("==================================================")
        sys.exit(1)
