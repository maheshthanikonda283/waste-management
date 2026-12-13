# EcoSort AI 2.0 — REST & WebSocket API Reference

Interactive OpenAPI docs are served live at `http://localhost:8000/docs`.

## System
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/health` | Service health, DB connectivity, WS client count, detector mode |

## Auth & Users
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/auth/login` | Authenticate and receive JWT bearer token |
| `POST` | `/api/auth/register` | Register a new citizen account |
| `GET` | `/api/auth/me` | Current authenticated user profile |
| `GET` | `/api/users` | List registered users and RBAC roles |

## Dashboard
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/dashboard/summary` | KPIs, machine status, recent WS events, monthly trends |

## AI Detection
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/detection/categories` | All 9 waste categories + `unknown` with disposal guidance & factors |
| `POST` | `/api/detection/image` | Multipart image upload (`?source=upload&auto_sort=true`) |
| `GET` | `/api/detection/history` | Recent detection logs and detector load status |

## Robotic Sorting
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/sorting/status` | Conveyor & servo state, E-stop flag, interlock status |
| `POST` | `/api/sorting/simulate` | Safety-checked sorting cycle (`category`, `confidence`, `simulate_jam`) |
| `POST` | `/api/sorting/manual-override` | `emergency_stop`, `reset`, or `force_sort` |
| `GET` | `/api/sorting/history` | Sorting event history |

## Smart Bins & Predictive ML
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/bins` | List smart bins (filterable by `ward_id`, `category`) |
| `POST` | `/api/bins` | Register a new smart bin |
| `GET` | `/api/bins/{bin_id}` | Bin details and recent telemetry readings |
| `POST` | `/api/bins/readings` | Ingest ultrasonic/load-cell reading with anomaly detection |
| `POST` | `/api/bins/predict` | Train & compare LinearRegression, RandomForest, GradientBoosting |

## City Analytics
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/city/overview` | City totals, waste breakdown, vehicles |
| `GET` | `/api/city/wards` | Ward-level efficiency & critical bin counts |
| `GET` | `/api/city/hotspots` | Bins above fill threshold (`?threshold=80`) |

## Mobile / Citizen
| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/citizen/reports` | Submit report (privacy masking on by default) |
| `GET` | `/api/citizen/reports` | List citizen reports |
| `PATCH` | `/api/citizen/reports/{id}` | Update report status |
| `GET` | `/api/recycling-centers` | Nearby recycling, e-waste, composting centers |

## Collection & Route Optimization
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/collection/tasks` | Pending & assigned collection tasks |
| `POST` | `/api/collection/tasks/{id}/complete` | Mark task completed and reset bin fill |
| `POST` | `/api/collection/routes/optimize` | Run CVRP optimization (OR-Tools / 2-opt fallback) |
| `GET` | `/api/collection/routes` | Stored optimized routes |

## Sustainability, Models, Alerts & Audit
| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/sustainability/overview` | Totals, monthly trends, factors, AI recommendations |
| `GET` | `/api/sustainability/reports` | Generated sustainability reports |
| `GET` | `/api/models/performance` | Logged vision & regression evaluation metrics |
| `POST` | `/api/models/train` | Trigger baseline bin-fill model training |
| `GET` | `/api/notifications` | System alerts & notifications |
| `PATCH` | `/api/notifications/{id}/read` | Mark notification read |
| `GET` | `/api/audit-logs` | Security & operational audit log |
| `GET` / `PATCH` | `/api/config` | View/update thresholds and operating mode |

## Real-Time WebSocket
- `WS /ws/live`: Broadcasts `detection`, `sorting_event`, `sorting_override`, `bin_update`, `citizen_report`, and `routes_optimized` events with UUID deduplication IDs and UTC timestamps.
