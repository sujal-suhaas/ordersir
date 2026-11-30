import { useEffect, useState } from "react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
} from "react-router";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  ChefHat,
  Grid2X2,
  LayoutDashboard,
  LogOut,
  Utensils,
} from "lucide-react";
import { Entry } from "./features/entry/Entry";
import {
  destination,
  queries,
  restoreSession,
  signOut,
  useSession,
} from "./features/entry/session";
import { Admin, Kitchen, Waiter } from "./features/service/Workspaces";

function Screens() {
  const session = useSession();
  const location = useLocation();
  const [restoring, setRestoring] = useState(true);
  const [restoreError, setRestoreError] = useState(false);
  const [leaving, setLeaving] = useState(false);
  const [logoutError, setLogoutError] = useState("");
  function restore() {
    setRestoring(true);
    setRestoreError(false);
    void restoreSession()
      .catch(() => setRestoreError(true))
      .finally(() => setRestoring(false));
  }
  useEffect(() => {
    restore();
  }, []);
  useEffect(() => {
    const heading = document.querySelector<HTMLElement>("h1");
    heading?.focus({ preventScroll: true });
    document.title =
      heading && heading.textContent !== "OrderSir"
        ? heading.textContent + " · OrderSir"
        : "OrderSir";
  }, [location.pathname, restoring, session?.principal.id]);
  if (restoring)
    return (
      <div className="boot-state" role="status">
        Opening OrderSir…
      </div>
    );
  if (restoreError)
    return (
      <div className="boot-state" role="alert">
        Could not check your session. <button onClick={restore}>Retry</button>
      </div>
    );
  if (!session)
    return location.pathname === "/" ? <Entry /> : <Navigate to="/" replace />;
  const home = destination(session.principal.role);
  if (location.pathname !== home) return <Navigate to={home} replace />;
  const role =
    home === "/admin" ? "Admin" : home === "/waiter" ? "Waiter" : "Kitchen";
  const RoleIcon =
    role === "Admin" ? LayoutDashboard : role === "Waiter" ? Grid2X2 : ChefHat;
  async function logout() {
    setLeaving(true);
    setLogoutError("");
    try {
      await signOut();
    } catch {
      setLogoutError("Could not sign out. Please try again.");
    } finally {
      setLeaving(false);
    }
  }
  return (
    <div className="app-shell">
      <aside className="rail" aria-label="Workspace navigation">
        <div className="rail-brand">
          <Utensils size={23} />
          <span>OrderSir</span>
        </div>
        <div className="rail-current">
          <RoleIcon size={19} />
          <span>{role}</span>
        </div>
        <div className="rail-user">
          <span>{session.principal.name}</span>
          <button
            aria-label="Sign out"
            disabled={leaving}
            onClick={() => void logout()}
          >
            <LogOut size={18} />
            <span>{leaving ? "Signing out…" : "Sign out"}</span>
          </button>
        </div>
      </aside>
      <main className="view">
        {logoutError && (
          <p role="alert" className="inline-error">
            {logoutError}
          </p>
        )}
        <Routes>
          <Route path="/waiter" element={<Waiter />} />
          <Route path="/kitchen" element={<Kitchen />} />
          <Route path="/admin" element={<Admin />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queries}>
      <BrowserRouter>
        <Screens />
      </BrowserRouter>
    </QueryClientProvider>
  );
}
