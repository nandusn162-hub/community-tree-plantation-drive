from flask import Blueprint, jsonify, render_template, request, url_for
from models import PlantationZone, Sapling
from routes.auth import login_required
from services.analytics_service import get_full_analytics

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/")
@login_required
def survival_analytics():
    """Page 11: Deep Survival Analytics & Comparisons calculated strictly from DB."""
    analytics = get_full_analytics()
    return render_template("analytics.html", analytics=analytics)


@analytics_bp.route("/api/data")
@login_required
def api_analytics_data():
    """JSON endpoint returning live survival analytics for Chart.js."""
    return jsonify(get_full_analytics())


@analytics_bp.route("/map")
def plantation_map():
    """Page 12: Interactive Leaflet + OpenStreetMap view of all saplings and zones."""
    zones = PlantationZone.query.order_by(PlantationZone.name.asc()).all()
    species_list = sorted(
        {row[0] for row in Sapling.query.with_entities(Sapling.species_name).distinct().all()}
    )
    return render_template("map.html", zones=zones, species_list=species_list)


@analytics_bp.route("/api/map-data")
def api_map_data():
    """JSON endpoint providing filtered sapling markers and zone overlays for Leaflet."""
    zone_id = request.args.get("zone_id", type=int)
    species = request.args.get("species", "").strip()
    condition = request.args.get("condition", "").strip()

    query = Sapling.query
    if zone_id:
        query = query.filter(Sapling.zone_id == zone_id)
    if species:
        query = query.filter(Sapling.species_name == species)

    saplings = query.all()
    markers = []
    for s in saplings:
        if s.latitude is None or s.longitude is None:
            continue
        cond = s.current_condition
        if condition and cond != condition:
            continue
        latest = s.latest_inspection
        markers.append(
            {
                "sapling_code": s.sapling_code,
                "species_name": s.species_name,
                "zone_name": s.zone.name if s.zone else "",
                "zone_id": s.zone_id,
                "location_detail": s.location_detail,
                "plantation_date": s.plantation_date.isoformat(),
                "planter_name": s.planter_name,
                "condition": cond,
                "latest_inspection_date": latest.inspection_date.isoformat() if latest else None,
                "latitude": s.latitude,
                "longitude": s.longitude,
                "details_url": url_for("saplings.sapling_details", sapling_code=s.sapling_code),
            }
        )

    zones = [
        {
            "id": z.id,
            "name": z.name,
            "code": z.code,
            "area_description": z.area_description,
            "latitude": z.latitude,
            "longitude": z.longitude,
            "target_saplings": z.target_saplings,
            "soil_type": z.soil_type,
        }
        for z in PlantationZone.query.all()
        if z.latitude is not None and z.longitude is not None
    ]

    return jsonify({"saplings": markers, "zones": zones})
