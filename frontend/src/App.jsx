import { useEffect, useState } from "react";
import {
  Bell, Bot, Camera, Cpu, LayoutDashboard, Leaf, LogIn, LogOut, Map, Menu, MessageSquareWarning,
  Moon, Route, Server, Settings, Sun, Trash2, Users, Wifi, WifiOff, X,
} from "lucide-react";
import { useLiveWebSocket } from "./hooks/useWebSocket";
import { api, setStoredToken } from "./services/api";
import {
  CitizenReportsPage, CityWasteMapPage, LiveDetectionPage,
  MainDashboardPage, RoboticSortingPage, SmartBinsPage,
} from "./pages/CorePages";
import {
  AlertsPage, ConfigPage, DevicesPage, ModelPerformancePage,
  RouteOptimizationPage, SustainabilityPage, UsersRolesPage,
} from "./pages/OpsPages";

const NAV_ITEMS = [
  { id: "dashboard", label: "Main Dashboard", icon: LayoutDashboard, comp: MainDashboardPage },
  { id: "detection", label: "Live AI Detection", icon: Camera, comp: LiveDetectionPage },
  { id: "sorting", label: "Robotic Sorting Sim", icon: Bot, comp: RoboticSortingPage },
  { id: "bins", label: "Smart Bin Monitor", icon: Trash2, comp: SmartBinsPage },
  { id: "map", label: "City Waste Map", icon: Map, comp: CityWasteMapPage },
  { id: "reports", label: "Mobile App Reports", icon: MessageSquareWarning, comp: CitizenReportsPage },
  { id: "routes", label: "Route Optimization", icon: Route, comp: RouteOptimizationPage },
  { id: "sustainability", label: "Environmental Analytics", icon: Leaf, comp: SustainabilityPage },
  { id: "models", label: "AI Model Performance", icon: Cpu, comp: ModelPerformancePage },
  { id: "devices", label: "Devices & Sensors", icon: Server, comp: DevicesPage },
  { id: "alerts", label: "Alerts & Notifications", icon: Bell, comp: AlertsPage },
  { id: "users", label: "Users & Roles", icon: Users, comp: UsersRolesPage },
  { id: "config", label: "System Configuration", icon: Settings, comp: ConfigPage },
];

export default function App() {
  const [activeId, setActiveId] = useState("dashboard");
  const [dark, setDark] = useState(true);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [authModalOpen, setAuthModalOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState(() => {
    try { return JSON.parse(localStorage.getItem("ecosort_user") || "null"); } catch { return null; }
  });
  const [email, setEmail] = useState("admin@ecosort.demo");
  const [password, setPassword] = useState("EcoAdmin@2026");
  const [authErr, setAuthErr] = useState("");
  const { connected, lastEvent, serverless } = useLiveWebSocket();

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthErr("");
    try {
      const res = await api.login(email, password);
      setStoredToken(res.access_token);
      localStorage.setItem("ecosort_user", JSON.stringify(res.user));
      setCurrentUser(res.user);
      setAuthModalOpen(false);
    } catch (err) {
      setAuthErr(err.message);
    }
  };

  const handleLogout = () => {
    setStoredToken(null);
    localStorage.removeItem("ecosort_user");
    setCurrentUser(null);
  };

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  const current = NAV_ITEMS.find((n) => n.id === activeId) || NAV_ITEMS[0];
  const ActiveComp = current.comp;

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      {/* Mobile overlay */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setDrawerOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform border-r border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 transition-transform lg:static lg:translate-x-0 ${
          drawerOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b border-slate-200 dark:border-slate-800">
          <div>
            <h1 className="text-base font-bold text-emerald-500">EcoSort AI 2.0</h1>
            <p className="text-[10px] uppercase tracking-wider text-slate-400">Smart Waste Ecosystem</p>
          </div>
          <button className="lg:hidden" onClick={() => setDrawerOpen(false)}>
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="p-2.5 space-y-1 overflow-y-auto h-[calc(100vh-4rem)]">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = item.id === activeId;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveId(item.id);
                  setDrawerOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 rounded-lg px-3 py-2 text-xs font-medium transition ${
                  active
                    ? "bg-emerald-600 text-white shadow-sm"
                    : "text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-950/80 backdrop-blur px-4 lg:px-6">
          <div className="flex items-center gap-3">
            <button className="lg:hidden" onClick={() => setDrawerOpen(true)}>
              <Menu className="h-5 w-5" />
            </button>
            <h2 className="text-sm sm:text-base font-semibold">{current.label}</h2>
          </div>

          <div className="flex items-center gap-3">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                connected
                  ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-400"
                  : serverless
                  ? "border-sky-500/30 bg-sky-500/10 text-sky-400"
                  : "border-slate-600 bg-slate-800/50 text-slate-400"
              }`}
            >
              {connected ? <Wifi className="h-3 w-3" /> : <WifiOff className="h-3 w-3" />}
              {connected ? "WS Live" : serverless ? "REST Mode" : "WS Offline"}
            </span>
            {currentUser ? (
              <button
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 dark:border-slate-700 px-2.5 py-1.5 text-[11px] font-medium hover:bg-slate-100 dark:hover:bg-slate-800"
                title={`Signed in as ${currentUser.email}`}
              >
                <span className="capitalize text-emerald-400">{currentUser.role}</span>
                <LogOut className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button
                onClick={() => setAuthModalOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-[11px] font-semibold text-white hover:bg-emerald-500"
              >
                <LogIn className="h-3.5 w-3.5" /> Sign In
              </button>
            )}
            <button
              onClick={() => setDark((d) => !d)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 p-2 hover:bg-slate-100 dark:hover:bg-slate-800"
              aria-label="Toggle theme"
            >
              {dark ? <Sun className="h-4 w-4 text-amber-400" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">
          <ActiveComp liveEvent={lastEvent} />
        </main>
      </div>

      {authModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form onSubmit={handleLogin} className="w-full max-w-sm rounded-xl border border-slate-700 bg-slate-900 p-5 space-y-3 text-xs shadow-xl">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-bold text-white">EcoSort Role Sign In</h3>
              <button type="button" onClick={() => setAuthModalOpen(false)}><X className="h-4 w-4 text-slate-400" /></button>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {[
                ["Admin", "admin@ecosort.demo", "EcoAdmin@2026"],
                ["Supervisor", "supervisor@ecosort.demo", "EcoSuper@2026"],
                ["Driver", "driver@ecosort.demo", "EcoDriver@2026"],
                ["Citizen", "citizen@ecosort.demo", "EcoCitizen@2026"],
              ].map(([lbl, em, pw]) => (
                <button
                  key={lbl}
                  type="button"
                  onClick={() => { setEmail(em); setPassword(pw); }}
                  className="rounded border border-slate-700 px-2 py-1 text-[10px] hover:bg-slate-800 text-slate-300"
                >
                  {lbl}
                </button>
              ))}
            </div>
            <input value={email} onChange={(e) => setEmail(e.target.value)} type="email" required placeholder="Email" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white" />
            <input value={password} onChange={(e) => setPassword(e.target.value)} type="password" required placeholder="Password" className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-white" />
            {authErr && <p className="text-rose-400">{authErr}</p>}
            <button type="submit" className="w-full rounded-lg bg-emerald-600 py-2 font-semibold text-white hover:bg-emerald-500">Sign In</button>
          </form>
        </div>
      )}
    </div>
  );
}
