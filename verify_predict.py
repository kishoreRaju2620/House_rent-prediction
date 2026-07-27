import subprocess
import time
import requests
import sys

def verify_system():
    print("Starting FastAPI server in the background for verification...")
    # Start the FastAPI server using uvicorn
    # We run it on port 8001 to avoid conflicts with any running uvicorn instance
    server_process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app:app", "--port", "8001"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    
    # Wait for the server to spin up
    max_retries = 30
    url_locations = "http://127.0.0.1:8001/api/locations"
    url_predict = "http://127.0.0.1:8001/api/predict"
    
    print("Waiting for server to become responsive...")
    server_started = False
    for i in range(max_retries):
        try:
            response = requests.get(url_locations, timeout=1)
            if response.status_code == 200:
                server_started = True
                print("Server is up and running!")
                break
        except requests.exceptions.RequestException:
            pass
        time.sleep(0.5)
        
    if not server_started:
        print("Error: Server failed to start.")
        server_process.terminate()
        return False

    success = True
    
    # Test 1: Fetch Locations
    try:
        print("Testing GET /api/locations...")
        res = requests.get(url_locations)
        data = res.json()
        locations = data.get("locations", [])
        print(f"  Received {len(locations)} locations from API.")
        if len(locations) == 0:
            print("  FAIL: No locations returned.")
            success = False
        else:
            print(f"  SUCCESS: First 5 locations: {locations[:5]}")
    except Exception as e:
        print(f"  FAIL: Error fetching locations: {e}")
        success = False

    # Test 2: Verify Prediction (Electronic City)
    try:
        print("Testing POST /api/predict (Electronic City, 1500 sqft, 2 BHK, 2 Bath)...")
        payload = {
            "location": "Electronic City",
            "total_sqft": 1500.0,
            "bath": 2,
            "bhk": 2
        }
        res = requests.post(url_predict, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Status code {res.status_code}")
            success = False
        else:
            data = res.json()
            price_lakhs = data.get("price_lakhs")
            price_crores = data.get("price_crores")
            price_usd = data.get("price_usd")
            print(f"  SUCCESS: Prediction: {price_lakhs} Lakhs (Rs. {price_crores} Cr / ${price_usd:,.2f})")
            if price_lakhs <= 0:
                print("  FAIL: Price prediction is non-positive.")
                success = False
    except Exception as e:
        print(f"  FAIL: Error testing prediction: {e}")
        success = False

    # Test 3: Verify Prediction ('other' fallback)
    try:
        print("Testing POST /api/predict with unknown location ('nonexistent location' fallback to 'other')...")
        payload = {
            "location": "nonexistent location",
            "total_sqft": 1200.0,
            "bath": 2,
            "bhk": 2
        }
        res = requests.post(url_predict, json=payload)
        if res.status_code != 200:
            print(f"  FAIL: Status code {res.status_code}")
            success = False
        else:
            data = res.json()
            price_lakhs = data.get("price_lakhs")
            print(f"  SUCCESS: Prediction: {price_lakhs} Lakhs")
    except Exception as e:
        print(f"  FAIL: Error testing fallback prediction: {e}")
        success = False

    # Clean up and terminate server
    print("Terminating verification server...")
    server_process.terminate()
    server_process.wait()
    print("Server terminated.")
    
    return success

if __name__ == "__main__":
    test_result = verify_system()
    if test_result:
        print("\nALL VERIFICATION TESTS PASSED SUCCESSFULLY!")
        sys.exit(0)
    else:
        print("\nVERIFICATION TESTS FAILED!")
        sys.exit(1)
