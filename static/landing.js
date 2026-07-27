document.addEventListener("DOMContentLoaded", () => {
    const heroLocationSelect = document.getElementById("hero-location");
    const heroForm = document.getElementById("hero-calc-form");
    const heroResultBox = document.getElementById("hero-result");
    const heroBtn = document.getElementById("hero-calc-btn");

    // 1. Load Locations dynamically from FastAPI
    async function loadLocations() {
        try {
            const response = await fetch("/api/locations");
            if (!response.ok) throw new Error("Failed to fetch locations");
            const data = await response.json();
            
            if (data.locations && data.locations.length > 0) {
                heroLocationSelect.innerHTML = '<option value="" disabled selected>Select location...</option>';
                data.locations.forEach(loc => {
                    const option = document.createElement("option");
                    option.value = loc;
                    option.textContent = loc;
                    if (loc.toLowerCase() === "electronic city") {
                        option.selected = true;
                    }
                    heroLocationSelect.appendChild(option);
                });
            }
        } catch (error) {
            console.error("Error loading locations:", error);
            heroLocationSelect.innerHTML = '<option value="Electronic City">Electronic City</option><option value="Whitefield">Whitefield</option><option value="Other">Other</option>';
        }
    }

    // 2. Handle Hero Quick Prediction Form
    if (heroForm) {
        heroForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            
            const location = heroLocationSelect.value || "Electronic City";
            const total_sqft = parseFloat(document.getElementById("hero-sqft").value) || 1200;
            const bhk = parseInt(document.getElementById("hero-bhk").value) || 2;
            const bath = parseInt(document.getElementById("hero-bath").value) || 2;

            heroBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Calculating...';
            heroBtn.disabled = true;

            try {
                const response = await fetch("/api/predict", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({
                        location: location,
                        total_sqft: total_sqft,
                        bhk: bhk,
                        bath: bath,
                        construction_age: 5,
                        has_solar: true
                    })
                });

                if (!response.ok) throw new Error("Prediction API Error");

                const result = await response.json();

                // Format results
                document.getElementById("res-price-lakhs").textContent = `₹ ${result.price_lakhs} Lakhs`;
                document.getElementById("res-price-crores").textContent = `₹ ${result.price_crores} Cr`;
                document.getElementById("res-monthly-rent").textContent = `₹ ${result.rental_estimate.monthly_rent.toLocaleString('en-IN')}`;
                document.getElementById("res-rental-yield").textContent = `${result.rental_estimate.annual_yield}%`;
                
                const gradeBadge = document.getElementById("res-energy-grade");
                gradeBadge.textContent = result.carbon_footprint.energy_grade;

                heroResultBox.classList.remove("hidden");
                heroResultBox.scrollIntoView({ behavior: "smooth", block: "nearest" });

            } catch (err) {
                console.error("Prediction failed:", err);
                alert("Failed to connect to valuation API. Please check server status.");
            } finally {
                heroBtn.innerHTML = '<i class="fa-solid fa-wand-magic-sparkles"></i> Predict Value Now';
                heroBtn.disabled = false;
            }
        });
    }

    // Initialize
    loadLocations();
});
