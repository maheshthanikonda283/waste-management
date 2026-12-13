import math
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import CollectionRoute, CollectionTask, CollectionVehicle, SmartBin


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlmb = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlmb / 2) ** 2
    return 2.0 * r * math.asin(math.sqrt(a))


def _two_opt(route: list[int], dist_matrix: list[list[float]]) -> list[int]:
    if len(route) <= 3:
        return route
    improved = True
    best = route[:]
    while improved:
        improved = False
        for i in range(1, len(best) - 2):
            for j in range(i + 1, len(best) - 1):
                a, b = best[i - 1], best[i]
                c, d = best[j], best[j + 1]
                if dist_matrix[a][c] + dist_matrix[b][d] + 1e-6 < dist_matrix[a][b] + dist_matrix[c][d]:
                    best[i : j + 1] = reversed(best[i : j + 1])
                    improved = True
    return best


def _solve_with_ortools(
    dist_matrix_m: list[list[int]],
    demands_kg: list[int],
    vehicle_capacities_kg: list[int],
) -> list[list[int]] | None:
    try:
        from ortools.constraint_solver import pywrapcp, routing_enums_pb2
    except ImportError:
        return None

    num_vehicles = len(vehicle_capacities_kg)
    manager = pywrapcp.RoutingIndexManager(len(dist_matrix_m), num_vehicles, 0)
    routing = pywrapcp.RoutingModel(manager)

    def distance_cb(from_index, to_index):
        return dist_matrix_m[manager.IndexToNode(from_index)][manager.IndexToNode(to_index)]

    transit_cb = routing.RegisterTransitCallback(distance_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(transit_cb)

    def demand_cb(from_index):
        return demands_kg[manager.IndexToNode(from_index)]

    demand_idx = routing.RegisterUnaryTransitCallback(demand_cb)
    routing.AddDimensionWithVehicleCapacity(demand_idx, 0, vehicle_capacities_kg, True, "Capacity")

    search = pywrapcp.DefaultRoutingSearchParameters()
    search.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    search.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    search.time_limit.seconds = 2

    solution = routing.SolveWithParameters(search)
    if not solution:
        return None

    routes = []
    for v_idx in range(num_vehicles):
        idx = routing.Start(v_idx)
        seq = []
        while not routing.IsEnd(idx):
            seq.append(manager.IndexToNode(idx))
            idx = solution.Value(routing.NextVar(idx))
        seq.append(0)
        if len(seq) > 2:
            routes.append(seq)
    return routes


def optimize_collection_routes(
    db: Session,
    min_fill_pct: float = 65.0,
    avg_speed_kmh: float = 24.0,
) -> dict[str, Any]:
    """Optimize waste collection routes using Google OR-Tools (if installed) or Nearest-Neighbor + 2-opt CVRP.

    Honesty note: uses Haversine distance estimates (scaled 1.28x road factor) without live traffic feeds.
    """
    bins = (
        db.query(SmartBin)
        .filter(SmartBin.fill_level_pct >= min_fill_pct)
        .order_by(SmartBin.fill_level_pct.desc())
        .all()
    )
    vehicles = db.query(CollectionVehicle).filter(CollectionVehicle.status.in_(["available", "en_route"])).all()

    if not bins or not vehicles:
        return {
            "status": "no_routes_needed",
            "message": "Either no bins meet the fill threshold or no vehicles are available.",
            "routes": [],
        }

    depot_lat, depot_lng = vehicles[0].depot_lat, vehicles[0].depot_lng
    nodes = [{"id": 0, "lat": depot_lat, "lng": depot_lng, "demand": 0.0, "bin": None}]
    for b in bins:
        nodes.append({"id": b.id, "lat": b.latitude, "lng": b.longitude, "demand": max(1.0, b.weight_kg), "bin": b})

    n = len(nodes)
    road_factor = 1.28  # indicative urban road-detour factor over straight-line Haversine
    dist_km = [
        [round(haversine_km(nodes[i]["lat"], nodes[i]["lng"], nodes[j]["lat"], nodes[j]["lng"]) * road_factor, 3) for j in range(n)]
        for i in range(n)
    ]
    dist_m = [[int(d * 1000) for d in row] for row in dist_km]
    demands_int = [int(round(node["demand"])) for node in nodes]
    capacities_int = [int(max(100, v.capacity_kg - v.current_load_kg)) for v in vehicles]

    ortools_routes = _solve_with_ortools(dist_m, demands_int, capacities_int)
    if ortools_routes is not None:
        solver_used = "google_ortools_cvrp"
        vehicle_sequences = ortools_routes
    else:
        solver_used = "nearest_neighbor_2opt_cvrp"
        unvisited = set(range(1, n))
        vehicle_sequences = []
        for cap in capacities_int:
            if not unvisited:
                break
            seq = [0]
            load = 0
            curr = 0
            while unvisited:
                feasible = [j for j in unvisited if load + demands_int[j] <= cap]
                if not feasible:
                    break
                nxt = min(feasible, key=lambda j: dist_km[curr][j])
                seq.append(nxt)
                load += demands_int[nxt]
                unvisited.remove(nxt)
                curr = nxt
            seq.append(0)
            if len(seq) > 2:
                seq = _two_opt(seq, dist_km)
                vehicle_sequences.append(seq)

    created_routes = []
    for idx, seq in enumerate(vehicle_sequences):
        v = vehicles[idx % len(vehicles)]
        total_dist = sum(dist_km[seq[i]][seq[i + 1]] for i in range(len(seq) - 1))
        total_load = sum(nodes[node_idx]["demand"] for node_idx in seq if node_idx != 0)
        stop_service_min = (len(seq) - 2) * 4.5
        est_duration_min = round((total_dist / max(10.0, avg_speed_kmh)) * 60.0 + stop_service_min, 1)

        stops = []
        for order, node_idx in enumerate(seq):
            nd = nodes[node_idx]
            if node_idx == 0:
                stops.append({
                    "order": order,
                    "type": "depot",
                    "label": "Municipal Depot",
                    "latitude": nd["lat"],
                    "longitude": nd["lng"],
                    "fill_level_pct": None,
                })
            else:
                b: SmartBin = nd["bin"]
                stops.append({
                    "order": order,
                    "type": "bin",
                    "bin_id": b.id,
                    "bin_code": b.bin_code,
                    "label": b.label,
                    "waste_category": b.waste_category,
                    "priority": b.priority,
                    "fill_level_pct": b.fill_level_pct,
                    "weight_kg": b.weight_kg,
                    "latitude": b.latitude,
                    "longitude": b.longitude,
                })

        route = CollectionRoute(
            route_code=f"RT-{uuid.uuid4().hex[:6].upper()}",
            vehicle_id=v.id,
            solver_used=solver_used,
            traffic_mode="static_haversine_estimate",
            status="planned",
            stops_json=stops,
            total_distance_km=round(total_dist, 2),
            estimated_duration_min=est_duration_min,
            total_load_kg=round(total_load, 1),
            bin_count=len(seq) - 2,
        )
        db.add(route)
        db.flush()

        for s in stops:
            if s["type"] == "bin":
                db.add(
                    CollectionTask(
                        route_id=route.id,
                        bin_id=s["bin_id"],
                        vehicle_id=v.id,
                        priority=s["priority"],
                        status="assigned",
                        estimated_weight_kg=s["weight_kg"],
                    )
                )

        created_routes.append({
            "id": route.id,
            "route_code": route.route_code,
            "vehicle_id": v.id,
            "vehicle_code": v.vehicle_code,
            "vehicle_name": v.name,
            "driver_name": v.driver_name,
            "solver_used": solver_used,
            "traffic_mode": "static_haversine_estimate",
            "traffic_notice": "No live traffic feed connected. Distances use Haversine × 1.28 urban road factor.",
            "total_distance_km": route.total_distance_km,
            "estimated_duration_min": route.estimated_duration_min,
            "total_load_kg": route.total_load_kg,
            "bin_count": route.bin_count,
            "stops": stops,
        })

    db.commit()
    return {
        "status": "optimized",
        "solver_used": solver_used,
        "traffic_mode": "static_haversine_estimate",
        "min_fill_threshold_pct": min_fill_pct,
        "routes": created_routes,
    }
