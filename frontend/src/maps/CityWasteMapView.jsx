import { CircleMarker, MapContainer, Polyline, Popup, TileLayer } from "react-leaflet";

export default function CityWasteMapView({
  center = [17.4126, 78.4482],
  zoom = 12,
  bins = [],
  centers = [],
  vehicles = [],
  routes = [],
  heightClass = "h-[460px]",
}) {
  const fillColor = (fill) => {
    if (fill >= 90) return "#ef4444";
    if (fill >= 75) return "#f59e0b";
    if (fill >= 45) return "#0ea5e9";
    return "#10b981";
  };

  const routeColors = ["#10b981", "#38bdf8", "#f59e0b", "#a855f7"];

  return (
    <div className={`${heightClass} w-full overflow-hidden rounded-xl border border-slate-200 dark:border-slate-800`}>
      <MapContainer center={center} zoom={zoom} scrollWheelZoom className="h-full w-full">
        <TileLayer
          attribution="&copy; OpenStreetMap contributors"
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        {routes.map((r, idx) => {
          const pts = (r.stops || []).map((s) => [s.latitude, s.longitude]);
          return pts.length > 1 ? (
            <Polyline
              key={r.route_code}
              positions={pts}
              pathOptions={{ color: routeColors[idx % routeColors.length], weight: 4, opacity: 0.85 }}
            />
          ) : null;
        })}

        {bins.map((b) => (
          <CircleMarker
            key={`bin-${b.id}`}
            center={[b.latitude, b.longitude]}
            radius={8}
            pathOptions={{
              color: fillColor(b.fill_level_pct),
              fillColor: fillColor(b.fill_level_pct),
              fillOpacity: 0.8,
              weight: 2,
            }}
          >
            <Popup>
              <div className="text-xs text-slate-900">
                <p className="font-bold">{b.bin_code} — {b.label}</p>
                <p>Category: <b>{b.waste_category}</b></p>
                <p>Fill: <b>{b.fill_level_pct}%</b> ({b.weight_kg} kg)</p>
                <p>Status: {b.sensor_status} {b.is_simulated ? "(Simulated)" : ""}</p>
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {centers.map((c) => (
          <CircleMarker
            key={`ctr-${c.id}`}
            center={[c.latitude, c.longitude]}
            radius={9}
            pathOptions={{ color: "#14b8a6", fillColor: "#0f766e", fillOpacity: 0.75, weight: 2 }}
          >
            <Popup>
              <div className="text-xs text-slate-900">
                <p className="font-bold">{c.name}</p>
                <p>Type: {c.center_type}</p>
                <p>{c.address}</p>
                <p className="text-slate-500">{c.operating_hours}</p>
              </div>
            </Popup>
          </CircleMarker>
        ))}

        {vehicles.map((v) => (
          <CircleMarker
            key={`veh-${v.id}`}
            center={[v.latitude, v.longitude]}
            radius={10}
            pathOptions={{ color: "#ffffff", fillColor: "#2563eb", fillOpacity: 0.95, weight: 2 }}
          >
            <Popup>
              <div className="text-xs text-slate-900">
                <p className="font-bold">{v.vehicle_code} — {v.name}</p>
                <p>Driver: {v.driver_name}</p>
                <p>Load: {v.current_load_kg} / {v.capacity_kg} kg</p>
                <p>Status: {v.status} (Simulated)</p>
              </div>
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  );
}
