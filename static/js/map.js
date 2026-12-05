const CONDITION_COLORS = {
  Alive: "#16a34a",
  "Needs Attention": "#eab308",
  Dead: "#dc2626",
  Uninspected: "#64748b",
};

function initPlantationMap(apiUrl) {
  const mapEl = document.getElementById("plantationMap");
  if (!mapEl || typeof L === "undefined") return;

  const map = L.map("plantationMap").setView([28.6902, 77.2102], 15);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  const markerLayer = L.layerGroup().addTo(map);
  const zoneLayer = L.layerGroup().addTo(map);

  const zoneSelect = document.getElementById("mapZoneFilter");
  const speciesSelect = document.getElementById("mapSpeciesFilter");
  const conditionSelect = document.getElementById("mapConditionFilter");
  const countBadge = document.getElementById("mapVisibleCount");

  function loadMapData() {
    const params = new URLSearchParams();
    if (zoneSelect && zoneSelect.value) params.set("zone_id", zoneSelect.value);
    if (speciesSelect && speciesSelect.value) params.set("species", speciesSelect.value);
    if (conditionSelect && conditionSelect.value) params.set("condition", conditionSelect.value);

    fetch(`${apiUrl}?${params.toString()}`)
      .then((res) => res.json())
      .then((data) => {
        markerLayer.clearLayers();
        zoneLayer.clearLayers();

        (data.zones || []).forEach((z) => {
          L.circle([z.latitude, z.longitude], {
            radius: 110,
            color: "#15803d",
            weight: 1.5,
            fillColor: "#22c55e",
            fillOpacity: 0.08,
          })
            .bindPopup(
              `<strong>${z.name} (${z.code})</strong><br/>Soil: ${z.soil_type}<br/>Target: ${z.target_saplings} saplings`
            )
            .addTo(zoneLayer);
        });

        const bounds = [];
        (data.saplings || []).forEach((s) => {
          const color = CONDITION_COLORS[s.condition] || "#64748b";
          const marker = L.circleMarker([s.latitude, s.longitude], {
            radius: 9,
            fillColor: color,
            color: "#ffffff",
            weight: 2.5,
            opacity: 1,
            fillOpacity: 0.92,
          });
          marker.bindPopup(`
            <div style="min-width:190px;font-family:inherit;">
              <div style="font-weight:800;color:#14532d;font-size:1rem;">${s.sapling_code}</div>
              <div style="font-weight:600;margin-bottom:4px;">${s.species_name}</div>
              <div style="font-size:0.84rem;color:#475569;">
                <strong>Zone:</strong> ${s.zone_name}<br/>
                <strong>Status:</strong> <span style="color:${color};font-weight:700;">${s.condition}</span><br/>
                <strong>Planted:</strong> ${s.plantation_date}<br/>
                <strong>Planter:</strong> ${s.planter_name}
              </div>
              <a href="${s.details_url}" style="display:inline-block;margin-top:8px;padding:4px 10px;background:#15803d;color:#fff;border-radius:6px;font-size:0.8rem;font-weight:600;">View Sapling Details →</a>
            </div>
          `);
          marker.addTo(markerLayer);
          bounds.push([s.latitude, s.longitude]);
        });

        if (countBadge) {
          countBadge.textContent = `${(data.saplings || []).length} sapling(s) shown`;
        }
        if (bounds.length > 0) {
          map.fitBounds(bounds, { padding: [35, 35], maxZoom: 16 });
        }
      })
      .catch((err) => console.error("Map load error:", err));
  }

  [zoneSelect, speciesSelect, conditionSelect].forEach((sel) => {
    if (sel) sel.addEventListener("change", loadMapData);
  });

  loadMapData();
}

function initCoordinatePicker(defaultLat, defaultLng) {
  const pickerEl = document.getElementById("coordinatePickerMap");
  const latInput = document.getElementById("latitudeInput");
  const lngInput = document.getElementById("longitudeInput");
  const gpsBtn = document.getElementById("useCurrentGpsBtn");
  if (!pickerEl || typeof L === "undefined" || !latInput || !lngInput) return;

  const startLat = parseFloat(latInput.value) || defaultLat || 28.6902;
  const startLng = parseFloat(lngInput.value) || defaultLng || 77.2102;

  const map = L.map("coordinatePickerMap").setView([startLat, startLng], 15);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  let pin = null;
  if (latInput.value && lngInput.value) {
    pin = L.marker([startLat, startLng]).addTo(map);
  }

  function setCoordinates(lat, lng) {
    const rLat = Number(lat).toFixed(6);
    const rLng = Number(lng).toFixed(6);
    latInput.value = rLat;
    lngInput.value = rLng;
    if (pin) {
      pin.setLatLng([rLat, rLng]);
    } else {
      pin = L.marker([rLat, rLng]).addTo(map);
    }
  }

  map.on("click", (e) => {
    setCoordinates(e.latlng.lat, e.latlng.lng);
  });

  if (gpsBtn) {
    gpsBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        alert("Browser geolocation is not supported on this device.");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setCoordinates(pos.coords.latitude, pos.coords.longitude);
          map.setView([pos.coords.latitude, pos.coords.longitude], 17);
        },
        () => alert("Could not acquire GPS location. You can click directly on the map instead.")
      );
    });
  }
}
