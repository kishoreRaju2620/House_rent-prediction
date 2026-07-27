document.addEventListener('DOMContentLoaded', () => {
    // Active state variable
    let selectedProperty = null;
    let shapChartInstance = null;
    let trendChartInstance = null;

    // Coordinate mapping for prominent Bangalore locations
    const neighborhoodCoords = {
        'Whitefield': [12.9698, 77.7500],
        'Electronic City': [12.8452, 77.6602],
        'Sarjapur Road': [12.9208, 77.6744],
        'Marathahalli': [12.9569, 77.7011],
        'Hsr Layout': [12.9103, 77.6409],
        'Indiranagar': [12.9719, 77.6412],
        'Kanakpura Road': [12.8711, 77.5501],
        'Thanisandra': [13.0547, 77.6326],
        'Yelahanka': [13.1007, 77.5963],
        'Hebbal': [13.0358, 77.5970],
        'Bannerghatta Road': [12.8893, 77.5961],
        'Uttarahalli': [12.9055, 77.5455],
        'Raja Rajeshwari Nagar': [12.9198, 77.5255],
        'Jayanagar': [12.9307, 77.5834],
        'Malleshwaram': [13.0031, 77.5696],
        'Kengeri': [12.8996, 77.4827],
        'Bellandur': [12.9304, 77.6784],
        'Varthur': [12.9392, 77.7431],
        'Kr Puram': [13.0118, 77.7061],
        'Hoodi': [12.9919, 77.7163]
    };

    // Location scores (Schools, Hospitals, Metro, Safety, Overall)
    const neighborhoodScores = {
        'whitefield': { schools: 84, health: 76, metro: 70, safety: 80, overall: 78 },
        'electronic city': { schools: 76, health: 70, metro: 82, safety: 82, overall: 77 },
        'sarjapur road': { schools: 80, health: 74, metro: 60, safety: 78, overall: 73 },
        'hsr layout': { schools: 90, health: 85, metro: 75, safety: 88, overall: 85 },
        'indiranagar': { schools: 92, health: 90, metro: 95, safety: 92, overall: 92 },
        'jayanagar': { schools: 95, health: 92, metro: 92, safety: 95, overall: 94 },
        'hebbal': { schools: 82, health: 80, metro: 65, safety: 84, overall: 78 },
        'bellandur': { schools: 82, health: 78, metro: 68, safety: 76, overall: 76 },
        'malleshwaram': { schools: 94, health: 90, metro: 90, safety: 94, overall: 92 }
    };

    // DOM Elements
    const navItems = document.querySelectorAll('.nav-item');
    const tabContents = document.querySelectorAll('.tab-content');
    const pageTitle = document.getElementById('page-title');
    const propertyBadge = document.getElementById('selected-property-badge');
    const badgeDetails = document.getElementById('badge-details');

    // Valuation Form DOM
    const locationSearch = document.getElementById('location-search');
    const locationSelect = document.getElementById('location');
    const sqftSlider = document.getElementById('total_sqft_slider');
    const sqftInput = document.getElementById('total_sqft');
    const sqftValDisplay = document.getElementById('sqft-val');
    const predictionForm = document.getElementById('prediction-form');

    // Valuation Output DOM
    const resultCard = document.getElementById('result-card');
    const resultPlaceholder = document.getElementById('result-placeholder');
    const resultContent = document.getElementById('result-content');
    const priceLakhsSpan = document.getElementById('price-lakhs');
    const priceCroresSpan = document.getElementById('price-crores');
    const priceUsdSpan = document.getElementById('price-usd');
    const savePortfolioBtn = document.getElementById('save-portfolio-btn');

    // 1. Handle Tab Switching
    navItems.forEach(item => {
        item.addEventListener('click', () => {
            const targetTabId = item.getAttribute('data-tab');
            
            navItems.forEach(i => i.classList.remove('active'));
            tabContents.forEach(t => t.classList.add('hidden'));
            
            item.classList.add('active');
            document.getElementById(targetTabId).classList.remove('hidden');
            
            // Set header title
            const labelText = item.querySelector('span').textContent;
            pageTitle.textContent = labelText;

            // Trigger tab specific loads
            if (targetTabId === 'portfolio-tab') {
                loadPortfolio();
            }
        });
    });

    // 2. Fetch Locations on startup
    let allLocations = [];
    fetch('/api/locations')
        .then(res => res.json())
        .then(data => {
            allLocations = data.locations;
            populateDropdowns(allLocations);
        })
        .catch(err => console.error("Error loading locations:", err));

    function populateDropdowns(locs) {
        locationSelect.innerHTML = '<option value="" disabled selected>Select location</option>';
        locs.forEach(loc => {
            const opt = document.createElement('option');
            opt.value = loc;
            opt.textContent = loc;
            locationSelect.appendChild(opt);
        });
    }

    // Sync Sliders & Numerical Inputs
    sqftSlider.addEventListener('input', (e) => {
        sqftInput.value = e.target.value;
        sqftValDisplay.textContent = `${e.target.value} sqft`;
    });

    sqftInput.addEventListener('input', (e) => {
        if (e.target.value >= 300 && e.target.value <= 25000) {
            sqftSlider.value = e.target.value;
            sqftValDisplay.textContent = `${e.target.value} sqft`;
        }
    });

    // Search and Filter dropdown
    locationSearch.addEventListener('focus', () => {
        locationSelect.style.display = 'block';
    });

    document.addEventListener('click', (e) => {
        if (!locationSearch.contains(e.target) && !locationSelect.contains(e.target)) {
            locationSelect.style.display = 'none';
        }
    });

    locationSearch.addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase().trim();
        const filtered = allLocations.filter(loc => loc.toLowerCase().includes(query));
        populateDropdowns(filtered);
        locationSelect.style.display = 'block';
    });

    locationSelect.addEventListener('change', () => {
        locationSearch.value = locationSelect.value;
        locationSelect.style.display = 'none';
        document.getElementById('filter-location').value = locationSelect.value;
        updateLocationScores(locationSelect.value);
        updateMapLocation(locationSelect.value);
    });

    // 3. Initialize Leaflet Maps
    // Location Map (in Location & Safety Tab)
    const mapCenter = [12.9716, 77.5946];
    const locMap = L.map('location-map').setView(mapCenter, 11);

    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        attribution: '&copy; OpenStreetMap contributors'
    }).addTo(locMap);

    let mapMarker = null;
    const hotspotsGroup = L.layerGroup().addTo(locMap);

    // Add neighborhood markers (hotspots)
    Object.entries(neighborhoodCoords).forEach(([name, coords]) => {
        const marker = L.marker(coords, { title: name }).addTo(hotspotsGroup);
        marker.bindPopup(`<b>${name}</b><br>Click to load scores & set in form`);
        marker.on('click', () => {
            selectLocationFromMap(name);
        });
    });

    function selectLocationFromMap(name) {
        const match = allLocations.find(l => l.toLowerCase() === name.toLowerCase());
        if (match) {
            locationSelect.value = match;
            locationSearch.value = match;
            document.getElementById('filter-location').value = match;
            updateLocationScores(match);
            updateMapLocation(match);
        }
    }

    function updateMapLocation(name) {
        if (mapMarker) {
            locMap.removeLayer(mapMarker);
        }
        const lookup = Object.keys(neighborhoodCoords).find(k => k.toLowerCase() === name.toLowerCase());
        if (lookup && neighborhoodCoords[lookup]) {
            const coords = neighborhoodCoords[lookup];
            locMap.setView(coords, 14);
            mapMarker = L.marker(coords, {
                icon: L.icon({
                    iconUrl: 'https://raw.githubusercontent.com/pointhi/leaflet-color-markers/master/img/marker-icon-2x-blue.png',
                    shadowUrl: 'https://cdnjs.cloudflare.com/ajax/libs/leaflet/0.7.7/images/marker-shadow.png',
                    iconSize: [25, 41],
                    iconAnchor: [12, 41],
                    popupAnchor: [1, -34],
                    shadowSize: [41, 41]
                })
            }).addTo(locMap);
            mapMarker.bindPopup(`<b>${name}</b><br>Selected Neighborhood`).openPopup();
        } else {
            locMap.setView(mapCenter, 11);
        }
    }

    // 4. Update Location Scores & Safety Ratings
    function updateLocationScores(locName) {
        const key = locName.toLowerCase().trim();
        const scores = neighborhoodScores[key] || { schools: 75, health: 70, metro: 65, safety: 78, overall: 72 };

        // Animate counting scores
        animateCount('schools-score', scores.schools);
        animateCount('health-score', scores.health);
        animateCount('metro-score', scores.metro);
        animateCount('overall-loc-score', scores.overall);

        // Safety scores
        animateCount('safety-score-num', scores.safety, "/100");
        const safetyIndexLbl = document.getElementById('safety-index-lbl');
        if (scores.safety >= 90) {
            safetyIndexLbl.textContent = "Excellent";
            safetyIndexLbl.className = "safety-value text-gold";
        } else if (scores.safety >= 80) {
            safetyIndexLbl.textContent = "Very Safe";
            safetyIndexLbl.className = "safety-value text-gold";
        } else if (scores.safety >= 70) {
            safetyIndexLbl.textContent = "Safe";
            safetyIndexLbl.className = "safety-value";
        } else {
            safetyIndexLbl.textContent = "Moderate";
            safetyIndexLbl.className = "safety-value text-rose";
        }
    }

    function animateCount(elemId, target, suffix = "") {
        const elem = document.getElementById(elemId);
        if (!elem) return;
        let current = 0;
        const duration = 500; // ms
        const step = target / 20;
        const timer = setInterval(() => {
            current += step;
            if (current >= target) {
                clearInterval(timer);
                elem.textContent = `${target}${suffix}`;
            } else {
                elem.textContent = `${Math.round(current)}${suffix}`;
            }
        }, 25);
    }

    // 5. Valuation Form Submit: POST /api/predict
    predictionForm.addEventListener('submit', (e) => {
        e.preventDefault();

        const location = locationSearch.value;
        const total_sqft = parseFloat(sqftInput.value);
        const bhk = parseInt(document.getElementById('bhk').value);
        const bath = parseInt(document.getElementById('bath').value);
        const age = parseInt(document.getElementById('construction_age').value);
        const solar = document.getElementById('has_solar').checked;

        if (!location) {
            alert('Please select a neighborhood first.');
            return;
        }

        const predictBtn = document.getElementById('predict-btn');
        const origText = predictBtn.innerHTML;
        predictBtn.innerHTML = `Calculating... <i class="fa-solid fa-spinner fa-spin"></i>`;
        predictBtn.disabled = true;

        fetch('/api/predict', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                location: location,
                total_sqft: total_sqft,
                bath: bath,
                bhk: bhk,
                construction_age: age,
                has_solar: solar
            })
        })
        .then(res => {
            if (!res.ok) throw new Error("Valuation calculation failed.");
            return res.json();
        })
        .then(data => {
            // Update Global State
            selectedProperty = {
                location: location,
                total_sqft: total_sqft,
                bath: bath,
                bhk: bhk,
                construction_age: age,
                has_solar: solar,
                price_lakhs: data.price_lakhs,
                price_crores: data.price_crores,
                price_usd: data.price_usd,
                shap_breakdown: data.shap_breakdown,
                monthly_rent: data.rental_estimate.monthly_rent,
                rental_yield: data.rental_estimate.annual_yield,
                annual_co2_kg: data.carbon_footprint.annual_co2_kg,
                sustainability_score: data.carbon_footprint.sustainability_score,
                energy_grade: data.carbon_footprint.energy_grade
            };

            // Enable Chatbot
            document.getElementById('chat-input').disabled = false;
            document.getElementById('chat-send-btn').disabled = false;

            // Show Top page Property Pill
            propertyBadge.classList.remove('hidden');
            badgeDetails.textContent = `${location} - ${total_sqft} sq.ft. (₹${data.price_lakhs}L)`;

            // Display price results
            animatePrice(data.price_lakhs, data.price_crores, data.price_usd);
            resultPlaceholder.classList.add('hidden');
            resultContent.classList.remove('hidden');
            resultCard.classList.add('success-border');

            // Render SHAP Explanation Chart
            document.getElementById('shap-card').classList.remove('hidden');
            renderShapChart(data.shap_breakdown);

            // Fetch Comparisons & KNN Recommendations
            fetchComparisons(location);
            fetchRecommendations(location, total_sqft, bath, bhk);

            // Fetch trends & forecasts
            fetchTrendsAndForecasts(location, data.price_lakhs);

            // Update rental values on tab
            updateRentalTab();

            // Update green energy values on tab
            updateGreenTab();

            // Run affordability checker
            runAffordabilityCalculator();
        })
        .catch(err => {
            console.error(err);
            alert("Error running valuation.");
        })
        .finally(() => {
            predictBtn.innerHTML = origText;
            predictBtn.disabled = false;
        });
    });

    function animatePrice(lakhs, crores, usd) {
        let currLakhs = 0.0;
        const step = lakhs / 30;
        const timer = setInterval(() => {
            currLakhs += step;
            if (currLakhs >= lakhs) {
                clearInterval(timer);
                priceLakhsSpan.textContent = lakhs.toFixed(2);
                priceCroresSpan.textContent = `₹${crores.toFixed(3)} Cr`;
                priceUsdSpan.textContent = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(usd);
            } else {
                priceLakhsSpan.textContent = currLakhs.toFixed(2);
                priceCroresSpan.textContent = `₹${(currLakhs/100).toFixed(3)} Cr`;
                priceUsdSpan.textContent = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(currLakhs * 1200);
            }
        }, 20);
    }

    // 6. SHAP Chart.js Implementation
    function renderShapChart(shap) {
        const ctx = document.getElementById('shapChart').getContext('2d');
        if (shapChartInstance) {
            shapChartInstance.destroy();
        }

        const features = ['Baseline Value', 'Area (Sqft)', 'Bathrooms', 'Bedrooms', 'Location'];
        const values = [
            shap.base_value,
            shap.area,
            shap.bathrooms,
            shap.bedrooms,
            shap.location
        ];

        // Colors: Gold for positive contributions, Red/Rose for negative ones
        const bgColors = values.map(v => v >= 0 ? 'rgba(212, 175, 55, 0.7)' : 'rgba(244, 63, 94, 0.7)');
        const borderColors = values.map(v => v >= 0 ? '#d4af37' : '#f43f5e');

        shapChartInstance = new Chart(ctx, {
            type: 'bar',
            data: {
                labels: features,
                datasets: [{
                    label: 'Contribution (Lakhs)',
                    data: values,
                    backgroundColor: bgColors,
                    borderColor: borderColors,
                    borderWidth: 1.5
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        grid: { color: 'rgba(255, 255, 255, 0.05)' },
                        ticks: { color: '#94a3b8' }
                    },
                    y: {
                        grid: { display: false },
                        ticks: { color: '#f8fafc', font: { weight: 'bold' } }
                    }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });

        // Generate SHAP NLG text description
        const shapText = document.getElementById('shap-explain-text');
        let text = `The average base property value is **₹${shap.base_value} Lakhs**. `;
        if (shap.area >= 0) text += `A larger area size adds **+₹${shap.area}L**. `;
        else text += `A smaller area size reduces the valuation by **-₹${Math.abs(shap.area)}L**. `;
        
        if (shap.location >= 0) text += `Its premium location adds **+₹${shap.location}L** in neighborhood equity. `;
        else text += `Its location adds **₹${shap.location}L** relative to the benchmark average. `;
        
        shapText.innerHTML = text;
    }

    // 7. Property Comparisons & KNN Recommendations
    function fetchComparisons(loc) {
        fetch('/api/compare', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ location: loc })
        })
        .then(res => res.json())
        .then(data => {
            const tbody = document.querySelector('#comparison-table tbody');
            tbody.innerHTML = '';
            if (data.properties.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" class="table-placeholder">No comparison properties found.</td></tr>';
                return;
            }
            data.properties.forEach(p => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${p.location}</td>
                    <td>${p.total_sqft}</td>
                    <td>${p.bhk} BHK</td>
                    <td>${p.bath} Bath</td>
                    <td class="text-gold font-bold">₹${p.price_lakhs} Lakhs</td>
                `;
                tbody.appendChild(tr);
            });
        });
    }

    function fetchRecommendations(loc, sqft, bath, bhk) {
        fetch('/api/recommend', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ location: loc, total_sqft: sqft, bath: bath, bhk: bhk })
        })
        .then(res => res.json())
        .then(data => {
            const container = document.getElementById('recommendations-container');
            container.innerHTML = '';
            data.recommendations.forEach(r => {
                const div = document.createElement('div');
                div.className = 'rec-card';
                div.innerHTML = `
                    <div class="rec-info">
                        <h4>${r.location}</h4>
                        <p>${r.total_sqft} sqft | ${r.bhk} BHK | ${r.bath} Bath</p>
                    </div>
                    <div class="rec-price">₹${r.price_lakhs}L</div>
                `;
                container.appendChild(div);
            });
        });
    }

    // 8. Trends and Appreciation Predictions Chart
    function fetchTrendsAndForecasts(loc, currentPrice) {
        fetch(`/api/trends?location=${loc}`)
        .then(res => res.json())
        .then(data => {
            // Investment Tab updates
            const scores = neighborhoodScores[loc.toLowerCase().trim()] || { overall: 75 };
            const invScore = Math.round((scores.overall + 85 + 78 + 80) / 4);
            document.getElementById('inv-score-num').textContent = `${invScore}%`;
            
            const invStatus = document.getElementById('inv-status-lbl');
            if (invScore >= 80) invStatus.textContent = "Highly Recommended";
            else if (invScore >= 70) invStatus.textContent = "Good Opportunity";
            else invStatus.textContent = "Moderate Buy";

            // Value Forecasts 1, 3, 5 years appreciation
            const appRate = data.appreciation_rate_pct / 100.0;
            const price1y = currentPrice * (1 + appRate);
            const price3y = currentPrice * ((1 + appRate) ** 3);
            const price5y = currentPrice * ((1 + appRate) ** 5);

            document.getElementById('forecast-1y').textContent = `₹${price1y.toFixed(1)} Lakhs`;
            document.getElementById('forecast-3y').textContent = `₹${price3y.toFixed(1)} Lakhs`;
            document.getElementById('forecast-5y').textContent = `₹${price5y.toFixed(1)} Lakhs`;

            // Draw Trend Chart
            renderTrendChart(data);
        });
    }

    function renderTrendChart(trendData) {
        const ctx = document.getElementById('trendChart').getContext('2d');
        if (trendChartInstance) {
            trendChartInstance.destroy();
        }

        // Years from 2021 to 2031 (historical + future predictions)
        const labels = ['2021', '2022', '2023', '2024', '2025', '2026 (Now)', '2027 (1Y)', '2029 (3Y)', '2031 (5Y)'];
        
        const histPPS = trendData.history.map(h => h.avg_price_per_sqft);
        const futPPS = trendData.future.map(f => f.projected_price_per_sqft);
        
        // Combine history and future prices
        const pricePerSqftData = [...histPPS, futPPS[0], futPPS[1], futPPS[2]];

        trendChartInstance = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Avg Rate (Rs./Sqft)',
                    data: pricePerSqftData,
                    borderColor: '#d4af37',
                    backgroundColor: 'rgba(212, 175, 55, 0.08)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.3,
                    pointBackgroundColor: '#ffffff',
                    pointRadius: 5
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: { grid: { color: 'rgba(255, 255, 255, 0.05)' }, ticks: { color: '#94a3b8' } },
                    y: { grid: { color: 'rgba(255, 255, 255, 0.05)' }, ticks: { color: '#94a3b8' } }
                },
                plugins: {
                    legend: { display: false }
                }
            }
        });
    }

    // 9. Rental Tab Updates
    function updateRentalTab() {
        if (!selectedProperty) return;
        
        document.getElementById('rental-rent-val').textContent = `₹${selectedProperty.monthly_rent.toLocaleString()} / month`;
        document.getElementById('rental-yield-val').textContent = `${selectedProperty.rental_yield.toFixed(2)}%`;
        
        document.getElementById('yield-monthly-lbl').textContent = `₹${selectedProperty.monthly_rent.toLocaleString()}`;
        document.getElementById('yield-annual-lbl').textContent = `₹${(selectedProperty.monthly_rent * 12).toLocaleString()}`;
        document.getElementById('yield-price-lbl').textContent = `₹${selectedProperty.price_lakhs} Lakhs`;
        document.getElementById('yield-result-lbl').textContent = `${selectedProperty.rental_yield.toFixed(2)}%`;
    }

    // 10. Green Energy Tab Updates
    function updateGreenTab() {
        if (!selectedProperty) return;
        
        document.getElementById('energy-grade-val').textContent = selectedProperty.energy_grade;
        
        const effLabel = document.getElementById('efficiency-lbl');
        if (selectedProperty.energy_grade.includes("A")) {
            effLabel.textContent = "High Efficiency";
            effLabel.className = "efficiency-label text-gold";
        } else {
            effLabel.textContent = "Standard Efficiency";
            effLabel.className = "efficiency-label";
        }
        
        document.getElementById('co2-footprint-val').textContent = `${selectedProperty.annual_co2_kg.toLocaleString()} kg CO₂/yr`;
        document.getElementById('sustain-score-val').textContent = `${selectedProperty.sustainability_score}/100`;

        // Update renovator checklist
        const list = document.getElementById('renovation-list');
        list.innerHTML = '';
        
        let renovations = [];
        if (!selectedProperty.has_solar) {
            renovations.push("Install rooftop solar panels. Estimated cost: ₹1.8L. This will cut emissions by 1,800 kg CO₂ and add approx **+₹2.2L** to property resale value.");
        } else {
            renovations.push("Solar panels active. Ensure regular glass plate cleaning to maintain peak conversion yields.");
        }
        
        if (selectedProperty.construction_age >= 10) {
            renovations.push("Upgrade wiring and switch to star-rated energy saving appliances. Resale value increase: **+₹1.2L**.");
        }
        
        renovations.push("Modernize bathrooms with low-flow gold fixtures and renovate kitchen cabinets. Resale value increase: **+₹3.0L**.");
        
        renovations.forEach(r => {
            const div = document.createElement('div');
            div.className = 'bullet-item';
            div.innerHTML = `<i class="fa-solid fa-arrow-right text-gold"></i> ${r}`;
            list.appendChild(div);
        });
    }

    // 11. Financial Calculators & Affordability
    // EMI Calculator
    const emiForm = document.getElementById('emi-form');
    emiForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const p = parseFloat(document.getElementById('loan-amount').value) * 100000;
        const r = parseFloat(document.getElementById('interest-rate').value) / 12 / 100;
        const n = parseFloat(document.getElementById('tenure').value) * 12;

        const emi = (p * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1);
        document.getElementById('monthly-emi-val').textContent = `₹${Math.round(emi).toLocaleString()}`;
        document.getElementById('emi-result-box').classList.remove('hidden');
    });

    // Loan Eligibility
    const eligForm = document.getElementById('eligibility-form');
    eligForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const salary = parseFloat(document.getElementById('monthly-salary').value);
        const existingEmis = parseFloat(document.getElementById('existing-emis').value || 0);
        const credit = parseInt(document.getElementById('credit-score').value);

        // Standard banking rule: Max total EMI load is 50% of monthly income
        const maxEmiAllowed = (salary * 0.5) - existingEmis;
        
        // Calculate max loan based on 8.5% interest and 20 years tenure
        const r = 0.085 / 12;
        const n = 20 * 12;
        
        let eligibleLoan = 0;
        if (maxEmiAllowed > 0) {
            eligibleLoan = maxEmiAllowed * (Math.pow(1 + r, n) - 1) / (r * Math.pow(1 + r, n));
        }

        // Adjust based on credit score
        if (credit < 600) eligibleLoan *= 0.4;
        else if (credit < 700) eligibleLoan *= 0.8;
        else if (credit >= 800) eligibleLoan *= 1.1;

        const loanLakhs = Math.max(0.0, roundPrice(eligibleLoan / 100000));
        document.getElementById('eligible-loan-val').textContent = `₹${loanLakhs.toFixed(2)} Lakhs`;
        
        const statusLbl = document.getElementById('loan-elig-status');
        if (loanLakhs > 0) {
            statusLbl.textContent = "Pre-approved Status";
            statusLbl.className = "res-status text-gold";
        } else {
            statusLbl.textContent = "Low Eligibility Profile";
            statusLbl.className = "res-status text-rose";
        }
        document.getElementById('eligibility-result-box').classList.remove('hidden');

        // Re-run affordability calculator as salary has changed
        runAffordabilityCalculator();
    });

    function roundPrice(val) {
        return Math.round(val * 100) / 100;
    }

    // Affordability Checker
    function runAffordabilityCalculator() {
        if (!selectedProperty) return;

        const salaryInput = parseFloat(document.getElementById('monthly-salary').value || 100000);
        const price = selectedProperty.price_lakhs * 100000;
        
        // Assume 20% downpayment, 80% loan size, 8.5% interest, 20yr tenure
        const loanAmount = price * 0.8;
        const r = 0.085 / 12;
        const n = 20 * 12;
        const expectedEmi = (loanAmount * r * Math.pow(1 + r, n)) / (Math.pow(1 + r, n) - 1);

        // Budget constraints
        const budget = salaryInput * 0.45; // max 45% of salary on home EMI
        
        let score = 0;
        let rating = "";
        let classColor = "";
        
        if (expectedEmi <= salaryInput * 0.25) {
            score = 98;
            rating = "Highly Affordable";
            classColor = "text-gold";
        } else if (expectedEmi <= salaryInput * 0.4) {
            score = 78;
            rating = "Comfortable";
            classColor = "text-gold";
        } else if (expectedEmi <= budget) {
            score = 55;
            rating = "Stretching Budget";
            classColor = "text-secondary";
        } else {
            score = 24;
            rating = "Unaffordable";
            classColor = "text-rose";
        }

        document.getElementById('afford-score-num').textContent = score;
        document.getElementById('afford-label').textContent = rating;
        document.getElementById('afford-label').className = `score-label ${classColor}`;

        const breakdown = document.getElementById('afford-breakdown-details');
        breakdown.innerHTML = `
            <div class="yield-math">
                <div class="yield-math-row"><span>Estimated House EMI:</span><span class="${classColor}">₹${Math.round(expectedEmi).toLocaleString()}</span></div>
                <div class="yield-math-row"><span>Your Monthly Salary:</span><span>₹${Math.round(salaryInput).toLocaleString()}</span></div>
                <div class="yield-math-row border-top"><span>Max Safe EMI Limit:</span><span>₹${Math.round(budget).toLocaleString()}</span></div>
            </div>
            <p class="small text-secondary" style="margin-top: 1rem;">
                ${score >= 50 ? "Buying this property fits within safe debt limits based on your salary." : "We recommend a lower value property or raising a larger downpayment to avoid financial strain."}
            </p>
        `;
    }

    // 12. AI Chatbot Advisor
    const chatForm = document.getElementById('chat-form');
    const chatInput = document.getElementById('chat-input');
    const chatHistory = document.getElementById('chat-history-box');

    chatForm.addEventListener('submit', (e) => {
        e.preventDefault();
        const msg = chatInput.value.trim();
        if (!msg || !selectedProperty) return;

        // Append user bubble
        appendChatBubble(msg, 'user');
        chatInput.value = '';

        // Fetch chatbot response
        fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: msg,
                property_details: selectedProperty
            })
        })
        .then(res => res.json())
        .then(data => {
            appendChatBubble(data.reply, 'system');
        })
        .catch(() => {
            appendChatBubble("I'm sorry, I encountered an error checking details. Try again.", 'system');
        });
    });

    function appendChatBubble(text, sender) {
        const div = document.createElement('div');
        div.className = `chat-bubble ${sender}`;
        div.innerHTML = `<p>${text}</p>`;
        chatHistory.appendChild(div);
        chatHistory.scrollTop = chatHistory.scrollHeight;
    }

    // 13. Portfolio and SQLite Database calls
    // Save current property
    savePortfolioBtn.addEventListener('click', () => {
        if (!selectedProperty) return;

        const name = prompt("Enter a custom name for this property:", `${selectedProperty.bhk} BHK in ${selectedProperty.location}`);
        if (name === null) return; // cancelled

        fetch('/api/portfolio/save', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                name: name,
                location: selectedProperty.location,
                total_sqft: selectedProperty.total_sqft,
                bath: selectedProperty.bath,
                bhk: selectedProperty.bhk,
                price: selectedProperty.price_lakhs
            })
        })
        .then(res => res.json())
        .then(data => {
            alert(data.message);
        })
        .catch(() => {
            alert("Error saving property.");
        });
    });

    function loadPortfolio() {
        fetch('/api/portfolio')
        .then(res => res.json())
        .then(data => {
            // Load Saved properties
            const savedList = document.getElementById('portfolio-saved-list');
            savedList.innerHTML = '';
            if (data.saved.length === 0) {
                savedList.innerHTML = '<p class="text-secondary small">No properties saved yet.</p>';
            } else {
                data.saved.forEach(s => {
                    const card = document.createElement('div');
                    card.className = 'saved-card';
                    card.innerHTML = `
                        <div class="saved-info">
                            <h4>${s.name}</h4>
                            <p>${s.location} | ${s.total_sqft} sqft | ${s.bhk} BHK | ${s.date}</p>
                        </div>
                        <div class="saved-card-right">
                            <span class="saved-price">₹${s.price_lakhs}L</span>
                            <button class="delete-saved-btn" data-id="${s.id}"><i class="fa-solid fa-trash-can"></i></button>
                        </div>
                    `;
                    savedList.appendChild(card);
                });
                
                // Add delete event bindings
                document.querySelectorAll('.delete-saved-btn').forEach(btn => {
                    btn.addEventListener('click', (e) => {
                        const id = btn.getAttribute('data-id');
                        if (confirm("Delete this property from saved favorites?")) {
                            fetch(`/api/portfolio/saved/${id}`, { method: 'DELETE' })
                            .then(() => loadPortfolio());
                        }
                    });
                });
            }

            // Load History list
            const historyList = document.getElementById('portfolio-history-list');
            historyList.innerHTML = '';
            if (data.history.length === 0) {
                historyList.innerHTML = '<p class="text-secondary small">No prediction history yet.</p>';
            } else {
                data.history.forEach(h => {
                    const div = document.createElement('div');
                    div.className = 'history-item';
                    div.innerHTML = `
                        <div>
                            <span class="hist-loc">${h.location}</span>
                            <div class="hist-desc">${h.total_sqft} sqft | ${h.bhk} BHK | ${h.date}</div>
                        </div>
                        <span class="hist-price">₹${h.price_lakhs.toFixed(1)}L</span>
                    `;
                    historyList.appendChild(div);
                });
            }
        });
    }

    // DB compare filter button
    const filterBtn = document.getElementById('apply-filter-btn');
    filterBtn.addEventListener('click', () => {
        const loc = document.getElementById('filter-location').value;
        const bhk = document.getElementById('filter-bhk').value;
        const budget = document.getElementById('filter-budget').value;
        
        const payload = {};
        if (loc) payload.location = loc;
        if (bhk) payload.bhk = parseInt(bhk);
        if (budget) payload.max_budget = parseFloat(budget);

        fetch('/api/compare', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        })
        .then(res => res.json())
        .then(data => {
            const tbody = document.querySelector('#comparison-table tbody');
            tbody.innerHTML = '';
            if (data.properties.length === 0) {
                tbody.innerHTML = '<tr><td colspan="5" class="table-placeholder">No matching properties found in database.</td></tr>';
                return;
            }
            data.properties.forEach(p => {
                const tr = document.createElement('tr');
                tr.innerHTML = `
                    <td>${p.location}</td>
                    <td>${p.total_sqft}</td>
                    <td>${p.bhk} BHK</td>
                    <td>${p.bath} Bath</td>
                    <td class="text-gold font-bold">₹${p.price_lakhs} Lakhs</td>
                `;
                tbody.appendChild(tr);
            });
        });
    });
});
