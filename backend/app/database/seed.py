from datetime import datetime, timedelta, timezone
import math
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    City,
    CitizenReport,
    CollectionTask,
    CollectionVehicle,
    Detection,
    EnvironmentalMetric,
    Location,
    ModelMetric,
    Notification,
    RecyclingCenter,
    Role,
    SensorReading,
    SmartBin,
    SortingEvent,
    SortingMachine,
    SustainabilityReport,
    User,
    Ward,
    WasteCategory,
)

WASTE_CATEGORIES_SEED = [
    {
        "slug": "plastic",
        "name": "Plastic",
        "bin_color": "Blue",
        "hex_color": "#2563EB",
        "compartment": "Plastic Compartment",
        "disposal_guidance": "Empty liquid, rinse lightly, and crush bottles before placing in the dry recyclables (Blue) bin. Local acceptance varies by resin code (#1 PET, #2 HDPE commonly accepted).",
        "cleaning_required": True,
        "recyclable_locally": True,
        "compostable": False,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 1.5,
        "factor_source": "Indicative estimate (EPA WARM / CPCB range; verify local facility)",
    },
    {
        "slug": "paper",
        "name": "Paper",
        "bin_color": "Blue",
        "hex_color": "#0EA5E9",
        "compartment": "Paper Compartment",
        "disposal_guidance": "Keep paper clean and dry. Greasy or food-soiled paper belongs in organic/compost or residual waste rather than dry paper recycling.",
        "cleaning_required": False,
        "recyclable_locally": True,
        "compostable": True,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 0.9,
        "factor_source": "Indicative estimate (EPA WARM range)",
    },
    {
        "slug": "cardboard",
        "name": "Cardboard",
        "bin_color": "Blue",
        "hex_color": "#0284C7",
        "compartment": "Paper/Cardboard Compartment",
        "disposal_guidance": "Flatten boxes, remove heavy plastic tape, and keep dry. Wax-coated or heavily food-stained cardboard should not enter standard paper recycling.",
        "cleaning_required": False,
        "recyclable_locally": True,
        "compostable": True,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 1.1,
        "factor_source": "Indicative estimate (EPA WARM range)",
    },
    {
        "slug": "metal",
        "name": "Metal",
        "bin_color": "Blue",
        "hex_color": "#64748B",
        "compartment": "Metal Compartment",
        "disposal_guidance": "Rinse aluminum/tin cans carefully. Sharp lids should be tucked or wrapped safely before dry recyclable collection.",
        "cleaning_required": True,
        "recyclable_locally": True,
        "compostable": False,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 3.2,
        "factor_source": "Indicative estimate (mixed aluminum/steel range)",
    },
    {
        "slug": "glass",
        "name": "Glass",
        "bin_color": "Blue",
        "hex_color": "#06B6D4",
        "compartment": "Glass Compartment",
        "disposal_guidance": "Rinse bottles and jars; separate metal lids. Broken glass should be wrapped, labeled, and handed to collectors separately for worker safety.",
        "cleaning_required": True,
        "recyclable_locally": True,
        "compostable": False,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 0.3,
        "factor_source": "Indicative estimate (EPA WARM range)",
    },
    {
        "slug": "organic",
        "name": "Organic Waste",
        "bin_color": "Green",
        "hex_color": "#16A34A",
        "compartment": "Compost Compartment",
        "disposal_guidance": "Place fruit/vegetable peels, food scraps, and garden trimmings in the wet/organic (Green) bin for composting or biomethanation. Avoid plastic bags.",
        "cleaning_required": False,
        "recyclable_locally": False,
        "compostable": True,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 0.45,
        "factor_source": "Indicative methane-avoidance estimate vs landfilling",
    },
    {
        "slug": "e-waste",
        "name": "E-Waste",
        "bin_color": "Yellow/Special",
        "hex_color": "#EAB308",
        "compartment": "Dedicated E-Waste Collection",
        "disposal_guidance": "Do NOT place in regular bins. Drop off batteries, chargers, phones, and circuit boards at an authorized e-waste collection point under E-Waste Management Rules.",
        "cleaning_required": False,
        "recyclable_locally": True,
        "compostable": False,
        "special_handling": True,
        "co2e_factor_kg_per_kg": 2.4,
        "factor_source": "Indicative recovery estimate (authorized dismantlers only)",
    },
    {
        "slug": "general",
        "name": "General Waste",
        "bin_color": "Grey/Black",
        "hex_color": "#475569",
        "compartment": "Residual Waste Compartment",
        "disposal_guidance": "Non-recyclable composite items, heavily soiled packaging, or sanitary-free residual waste. Minimize whenever reusable or recyclable alternatives exist.",
        "cleaning_required": False,
        "recyclable_locally": False,
        "compostable": False,
        "special_handling": False,
        "co2e_factor_kg_per_kg": 0.0,
        "factor_source": "No diversion credit applied",
    },
    {
        "slug": "hazardous",
        "name": "Hazardous Waste",
        "bin_color": "Red",
        "hex_color": "#DC2626",
        "compartment": "Secure Manual Review",
        "disposal_guidance": "MANUAL HANDLING REQUIRED. Keep chemicals, medicines, syringes, paints, pesticides, or pressurized aerosols isolated and hand over only to authorized hazardous/biomedical waste services.",
        "cleaning_required": False,
        "recyclable_locally": False,
        "compostable": False,
        "special_handling": True,
        "co2e_factor_kg_per_kg": 0.0,
        "factor_source": "Safety-first handling; no recycling claim",
    },
    {
        "slug": "unknown",
        "name": "Unknown / Uncertain",
        "bin_color": "Amber Inspection",
        "hex_color": "#F59E0B",
        "compartment": "Manual Inspection",
        "disposal_guidance": "The AI model did not reach sufficient confidence for automated sorting. Please inspect manually and verify material markings before disposal.",
        "cleaning_required": False,
        "recyclable_locally": False,
        "compostable": False,
        "special_handling": True,
        "co2e_factor_kg_per_kg": 0.0,
        "factor_source": "Unclassified item",
    },
]


def seed_database(db: Session) -> None:
    if db.query(Role).first():
        return

    now = datetime.now(timezone.utc)

    # 1. Roles
    roles_data = [
        ("admin", "Municipal administrator with full ecosystem control", ["*"]),
        ("supervisor", "Ward supervisor managing bins, routes, and alerts", ["bins", "routes", "reports", "analytics", "sorting"]),
        ("driver", "Collection vehicle driver viewing assigned routes", ["routes:read", "tasks:update"]),
        ("citizen", "Public citizen scanning waste and submitting reports", ["scan", "reports:create", "centers:read"]),
    ]
    roles = {}
    for name, desc, perms in roles_data:
        r = Role(name=name, description=desc, permissions=perms)
        db.add(r)
        roles[name] = r
    db.flush()

    # 2. City & Wards (Hyderabad - KPHB Colony & nearby wards, clearly labeled demonstration data)
    city = City(
        name="Hyderabad — KPHB Colony (Demo)",
        state="Telangana",
        country="India",
        center_lat=17.4948,
        center_lng=78.3996,
        population=6809970,
        is_demo_data=True,
    )
    db.add(city)
    db.flush()

    wards_seed = [
        ("W-01", "KPHB Phase 1 & 2", "Kukatpally Circle", 17.4915, 78.4015, 118000, 84.2),
        ("W-02", "KPHB Phase 3 & Metro", "Kukatpally Circle", 17.4948, 78.3996, 134000, 81.5),
        ("W-03", "KPHB Phase 6 & Forum", "Kukatpally Circle", 17.4842, 78.3890, 102000, 79.0),
        ("W-04", "JNTU & Nizampet Rd", "North-West Zone", 17.4988, 78.3912, 145000, 75.8),
        ("W-05", "Kukatpally Y-Junction", "Kukatpally Circle", 17.4849, 78.4138, 138000, 72.4),
        ("W-06", "Miyapur Link Zone", "North-West Zone", 17.4968, 78.3614, 152000, 76.1),
    ]
    wards = []
    for code, name, zone, lat, lng, pop, eff in wards_seed:
        w = Ward(
            city_id=city.id,
            code=code,
            name=name,
            zone=zone,
            center_lat=lat,
            center_lng=lng,
            population=pop,
            collection_efficiency_pct=eff,
            is_demo_data=True,
        )
        db.add(w)
        wards.append(w)
    db.flush()

    # 3. Users (demo accounts for RBAC)
    users_seed = [
        ("admin@ecosort.demo", "Ananya Rao", "EcoAdmin@2026", "admin", wards[0].id, 1240),
        ("supervisor@ecosort.demo", "Vikram Reddy", "EcoSuper@2026", "supervisor", wards[2].id, 680),
        ("driver@ecosort.demo", "Ramesh Naik", "EcoDriver@2026", "driver", wards[3].id, 420),
        ("citizen@ecosort.demo", "Priya Sharma", "EcoCitizen@2026", "citizen", wards[0].id, 315),
    ]
    users = {}
    for email, name, pw, rname, wid, pts in users_seed:
        u = User(
            email=email,
            full_name=name,
            password_hash=hash_password(pw),
            role_id=roles[rname].id,
            ward_id=wid,
            sustainability_points=pts,
            preferred_language="en",
        )
        db.add(u)
        users[rname] = u
    db.flush()

    # 4. Waste Categories
    for cat in WASTE_CATEGORIES_SEED:
        db.add(WasteCategory(**cat))
    db.flush()

    # 5. Locations
    loc_types = ["market", "residential", "hospital", "school", "office", "transit"]
    for i, w in enumerate(wards):
        db.add(
            Location(
                ward_id=w.id,
                name=f"{w.name} Central {loc_types[i % len(loc_types)].title()}",
                location_type=loc_types[i % len(loc_types)],
                address=f"Zone {w.zone}, {w.name}, Hyderabad",
                latitude=w.center_lat + 0.004,
                longitude=w.center_lng - 0.003,
            )
        )

    # 6. Smart Bins (18 bins across KPHB Colony & nearby Hyderabad wards)
    bin_specs = [
        ("BIN-101", "KPHB Phase 1 Main Gate", 0, "office", "plastic", 0.002, 0.003, 88.0, 29.5, "online"),
        ("BIN-102", "KPHB Phase 2 Park Lane", 0, "residential", "general", -0.003, 0.002, 72.0, 21.0, "online"),
        ("BIN-103", "KPHB Phase 1 Rythu Bazaar", 0, "market", "organic", 0.001, -0.004, 94.0, 48.2, "warning"),
        ("BIN-201", "KPHB Metro Station East", 1, "transit", "plastic", 0.002, 0.001, 54.0, 14.8, "online"),
        ("BIN-202", "KPHB Phase 3 Temple Rd", 1, "residential", "paper", -0.002, 0.003, 41.0, 10.2, "online"),
        ("BIN-203", "KPHB Phase 3 Community Block", 1, "residential", "organic", 0.004, -0.002, 79.0, 32.4, "online"),
        ("BIN-301", "Forum Sujana Mall Plaza", 2, "market", "organic", 0.002, 0.003, 91.0, 44.0, "warning"),
        ("BIN-302", "KPHB Phase 6 Clinic Precinct", 2, "hospital", "general", -0.002, -0.003, 66.0, 19.6, "online"),
        ("BIN-303", "KPHB Phase 6 Tech Hub", 2, "office", "metal", 0.003, -0.003, 48.0, 18.2, "online"),
        ("BIN-401", "JNTU Metro Crossroad", 3, "transit", "general", 0.002, 0.003, 96.0, 41.5, "warning"),
        ("BIN-402", "Nizampet Road Market", 3, "market", "organic", -0.003, 0.002, 85.0, 39.8, "online"),
        ("BIN-403", "JNTU Campus Gate 2", 3, "school", "paper", 0.001, -0.003, 36.0, 8.9, "online"),
        ("BIN-501", "Kukatpally Metro Concourse", 4, "transit", "plastic", 0.003, -0.002, 82.0, 26.4, "online"),
        ("BIN-502", "Kukatpally Vegetable Market", 4, "market", "organic", -0.004, 0.003, 93.0, 46.7, "warning"),
        ("BIN-503", "Vivekananda Nagar Sector B", 4, "residential", "glass", 0.002, 0.004, 58.0, 23.1, "online"),
        ("BIN-601", "Miyapur Metro Hub", 5, "transit", "general", 0.003, 0.002, 76.0, 25.3, "online"),
        ("BIN-602", "Hydernagar Colony Block 4", 5, "residential", "organic", -0.002, -0.003, 64.0, 28.0, "online"),
        ("BIN-603", "KPHB Electronics & IT Corridor", 5, "office", "e-waste", 0.004, -0.002, 31.0, 11.4, "online"),
    ]
    bins = []
    for code, label, wi, ltype, cat, dlat, dlng, fill, wt, sstat in bin_specs:
        w = wards[wi]
        prio = "critical" if fill >= 90 else ("high" if fill >= 75 else ("normal" if fill >= 45 else "low"))
        b = SmartBin(
            bin_code=code,
            label=label,
            ward_id=w.id,
            location_type=ltype,
            waste_category=cat,
            latitude=round(w.center_lat + dlat, 6),
            longitude=round(w.center_lng + dlng, 6),
            capacity_liters=240.0,
            fill_level_pct=fill,
            weight_kg=wt,
            battery_pct=max(32.0, 98.0 - (len(bins) * 3.1)),
            temperature_c=27.5 + (len(bins) % 6),
            sensor_status=sstat,
            is_simulated=True,
            last_collected_at=now - timedelta(hours=18 + (len(bins) % 12) * 3),
            last_reading_at=now - timedelta(minutes=4 + (len(bins) % 10)),
            priority=prio,
        )
        db.add(b)
        bins.append(b)
    db.flush()

    # Deterministic 24-point historical telemetry per bin (432 readings total) for ML baseline training
    for b_idx, b in enumerate(bins):
        base_rate = {"market": 4.2, "transit": 3.8, "hospital": 3.1, "office": 2.4, "residential": 2.6, "school": 2.0}.get(b.location_type, 2.5)
        for step in range(24):
            hours_ago = (23 - step) * 2
            progress = step / 23.0
            wave = 2.5 * math.sin((step + b_idx) * 0.65)
            hist_fill = max(5.0, min(99.0, b.fill_level_pct * (0.28 + 0.72 * progress) + wave * (1.0 - progress * 0.5)))
            hist_wt = round(hist_fill * 0.45, 2)
            dist_cm = round(max(2.0, (100.0 - hist_fill) * 0.85), 1)
            db.add(
                SensorReading(
                    bin_id=b.id,
                    fill_level_pct=round(hist_fill, 1),
                    weight_kg=hist_wt,
                    distance_cm=dist_cm,
                    battery_pct=round(min(100.0, b.battery_pct + (23 - step) * 0.08), 1),
                    temperature_c=round(b.temperature_c + math.cos(step * 0.5) * 1.4, 1),
                    is_anomaly=False,
                    source="simulator_seed",
                    recorded_at=now - timedelta(hours=hours_ago),
                )
            )

    # 7. Sorting Machine & Initial Sorting Events
    machine = SortingMachine(
        machine_code="SORT-SIM-01",
        name="EcoSort Conveyor Line A (Simulator)",
        mode="SIMULATION",
        status="idle",
        conveyor_speed_mps=0.65,
        servo_angle_deg=90.0,
        emergency_stop_engaged=False,
        safety_interlock_ok=True,
        hardware_connected=False,
        total_sorted=4,
        total_failed=1,
        ward_id=wards[0].id,
    )
    db.add(machine)
    db.flush()

    sample_events = [
        ("plastic", 0.86, "Plastic Compartment", 35.0, "sorted", "Confidence above threshold (0.60)"),
        ("organic", 0.79, "Compost Compartment", 145.0, "sorted", "Confidence above threshold (0.60)"),
        ("metal", 0.82, "Metal Compartment", 110.0, "sorted", "Confidence above threshold (0.60)"),
        ("unknown", 0.34, "Manual Inspection", 90.0, "blocked_low_confidence", "Safety interlock: low confidence (< 0.60)"),
        ("hazardous", 0.74, "Secure Manual Review", 90.0, "manual_review", "Safety interlock: hazardous category requires manual handling"),
    ]
    for idx, (cat, conf, comp, angle, stat, reason) in enumerate(sample_events):
        det = Detection(
            source="demo_seed",
            model_name="yolov8n-baseline",
            inference_mode="demo_seed",
            predicted_category=cat,
            confidence=conf,
            objects_json=[{"label": cat, "confidence": conf, "bbox": [120, 90, 320, 310]}],
            object_count=1,
            latency_ms=42.5 + idx * 4.2,
            sorting_destination=comp,
            requires_manual_review=(stat != "sorted"),
            visual_only_advisory=True,
            ward_id=wards[0].id,
            created_at=now - timedelta(minutes=(len(sample_events) - idx) * 18),
        )
        db.add(det)
        db.flush()
        db.add(
            SortingEvent(
                machine_id=machine.id,
                detection_id=det.id,
                category=cat,
                confidence=conf,
                target_compartment=comp,
                servo_angle_deg=angle,
                mode="SIMULATION",
                status=stat,
                reason=reason,
                duration_ms=850.0 + idx * 120,
                created_at=det.created_at,
            )
        )

    # 8. Collection Vehicles (around KPHB Colony, Hyderabad)
    vehicles_seed = [
        ("EV-COMP-01", "EcoTruck Alpha (EV)", "Ramesh Naik", 1500.0, 420.0, "available", 17.4925, 78.4010),
        ("EV-COMP-02", "EcoTruck Beta (EV)", "Suresh Kumar", 1200.0, 280.0, "available", 17.4865, 78.3935),
        ("CNG-COMP-03", "EcoTruck Gamma (CNG)", "Mahesh Yadav", 1800.0, 610.0, "en_route", 17.4980, 78.3870),
    ]
    for code, name, driver, cap, load, stat, lat, lng in vehicles_seed:
        db.add(
            CollectionVehicle(
                vehicle_code=code,
                name=name,
                driver_name=driver,
                driver_user_id=users["driver"].id if code == "EV-COMP-01" else None,
                capacity_kg=cap,
                current_load_kg=load,
                status=stat,
                latitude=lat,
                longitude=lng,
                depot_lat=17.4948,
                depot_lng=78.3996,
                is_simulated=True,
            )
        )
    db.flush()

    # Pending collection tasks for high-fill bins
    for b in bins:
        if b.fill_level_pct >= 75:
            db.add(
                CollectionTask(
                    bin_id=b.id,
                    priority=b.priority,
                    status="pending",
                    estimated_weight_kg=b.weight_kg,
                )
            )

    # 9. Recycling Centers (KPHB Colony & nearby Hyderabad demonstration locations)
    centers_seed = [
        ("KPHB Phase 1 Green Compost Park (Demo)", "composting", "KPHB Phase 1 Community Yard, Hyderabad", 0, 17.4910, 78.4032, ["organic", "paper", "cardboard"]),
        ("KPHB Phase 3 Dry Waste MRF (Demo)", "recycling", "Road No. 3, KPHB Colony, Hyderabad", 1, 17.4955, 78.3982, ["plastic", "paper", "cardboard", "metal", "glass"]),
        ("Forum & Phase 6 Recovery Point (Demo)", "recycling", "Near Forum Sujana Mall, KPHB Phase 6, Hyderabad", 2, 17.4848, 78.3895, ["plastic", "paper", "cardboard", "metal"]),
        ("JNTU Authorized E-Waste Drop-Off (Demo)", "e-waste", "JNTU Crossroad Tech Corridor, Hyderabad", 3, 17.4992, 78.3918, ["e-waste"]),
        ("Kukatpally Transfer & Disposal Station (Demo)", "authorized_disposal", "NH-65 Service Lane, Kukatpally, Hyderabad", 4, 17.4852, 78.4142, ["general", "hazardous", "e-waste"]),
        ("Miyapur Community Compost Unit (Demo)", "composting", "Miyapur Metro Link Rd, Hyderabad", 5, 17.4972, 78.3635, ["organic"]),
    ]
    for name, ctype, addr, wi, lat, lng, cats in centers_seed:
        db.add(
            RecyclingCenter(
                name=name,
                center_type=ctype,
                address=addr,
                ward_id=wards[wi].id,
                latitude=lat,
                longitude=lng,
                accepted_categories=cats,
                operating_hours="08:30 - 18:30",
                verified=False,
                is_demo_data=True,
            )
        )

    # 10. Citizen Reports
    reports_seed = [
        ("RPT-1001", "overflowing_bin", "Rythu Bazaar organic bin nearing overflow after morning market rush.", "in_progress", 17.4501, 78.3852, 0),
        ("RPT-1002", "illegal_dumping", "Mixed construction and plastic bags dumped beside service lane.", "submitted", 17.3468, 78.5515, 4),
        ("RPT-1003", "collection_request", "Bulk e-waste box (old routers and cables) ready for scheduled pickup.", "acknowledged", 17.4410, 78.3471, 1),
    ]
    for rcode, rtype, desc, stat, lat, lng, wi in reports_seed:
        db.add(
            CitizenReport(
                report_code=rcode,
                report_type=rtype,
                description=desc,
                status=stat,
                latitude=round(lat, 3),  # privacy-masked to ~110m grid
                longitude=round(lng, 3),
                location_masked=True,
                ward_id=wards[wi].id,
                reporter_id=users["citizen"].id,
            )
        )

    # 11. Environmental Metrics (6 months, clearly labeled demo + estimated)
    months = ["2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12"]
    cat_base = {
        "plastic": (420, 0.62, 1.5),
        "paper": (360, 0.71, 0.9),
        "cardboard": (310, 0.74, 1.1),
        "metal": (180, 0.78, 3.2),
        "glass": (210, 0.56, 0.3),
        "organic": (1280, 0.68, 0.45),
        "e-waste": (65, 0.80, 2.4),
        "general": (790, 0.05, 0.0),
    }
    for m_idx, month in enumerate(months):
        growth = 1.0 + m_idx * 0.04
        for cat, (base_kg, div_ratio, factor) in cat_base.items():
            measured = round(base_kg * growth, 1)
            diverted = round(measured * min(0.92, div_ratio + m_idx * 0.015), 1)
            landfill = round(measured - diverted, 1)
            co2e = round(diverted * factor, 1)
            db.add(
                EnvironmentalMetric(
                    period_month=month,
                    category=cat,
                    measured_kg=measured,
                    diverted_kg=diverted,
                    landfill_kg=landfill,
                    estimated_co2e_avoided_kg=co2e,
                    methodology_note="Indicative estimate from demonstration tonnage × EPA WARM/CPCB factor range",
                    is_demo_data=True,
                )
            )

    db.add(
        SustainabilityReport(
            title="Monthly Sustainability Digest — Demonstration Dataset (Dec 2026)",
            period_month="2026-12",
            total_processed_kg=4338.0,
            recycling_rate_pct=61.4,
            diversion_rate_pct=65.8,
            estimated_co2e_avoided_kg=2941.2,
            recommendations_json=[
                "Increase organic bin collection frequency in market wards (Madhapur & Kothapet) to cut overflow incidents.",
                "Expand dry-waste awareness for contaminated paper and greasy cardboard before recycling drop-off.",
                "Route dedicated e-waste pickups monthly from IT and electronics hubs (Kukatpally & Gachibowli).",
            ],
            data_label="DEMONSTRATION_AND_ESTIMATED",
            created_by_id=users["admin"].id,
        )
    )

    # 12. Initial Model Metric Records (honestly flagged as baseline / awaiting custom dataset training)
    db.add(
        ModelMetric(
            model_name="yolov8n-waste-baseline",
            model_type="vision_yolo",
            version="0.1.0-baseline",
            dataset_name="TACO/TrashNet preparation pipeline ready (not yet fine-tuned)",
            precision=None,
            recall=None,
            f1_score=None,
            map50=None,
            map50_95=None,
            inference_latency_ms=None,
            confusion_matrix_json={},
            is_evaluated_on_real_data=False,
            notes="Metrics intentionally left blank until real annotated validation dataset evaluation runs via ai/training/train_yolo.py. No fake accuracy values are hardcoded.",
        )
    )

    # 13. Notifications
    db.add_all([
        Notification(
            severity="critical",
            category="bin_alert",
            title="Critical Fill Level: BIN-401 (Secunderabad Station North)",
            message="Simulated ultrasonic sensor reports 96% capacity. Prioritized for next collection route.",
        ),
        Notification(
            severity="warning",
            category="bin_alert",
            title="High Fill Level: BIN-103 (Madhapur Rythu Bazaar)",
            message="Organic bin at 94% capacity. Schedule compost collection truck.",
        ),
        Notification(
            severity="info",
            category="sorting",
            title="Safety Interlock Verification Active",
            message="Hardware mode disabled. System running in SIMULATION mode with confidence threshold 0.60.",
        ),
    ])

    db.commit()
