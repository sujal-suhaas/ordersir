import { useState, type FormEvent } from "react";
import { ServiceNotices, useConfig } from "../../shared/ServiceNotices";
import {
  ArrowDownRight,
  ArrowRight,
  ChefHat,
  ChevronDown,
  KeyRound,
  LayoutDashboard,
  Utensils,
} from "lucide-react";
import type { components } from "../../shared/api.generated";
import { signIn } from "./session";

type Schemas = components["schemas"];
type Role = Schemas["DemoLogin"]["role"];

const roles = [
  {
    role: "waiter",
    name: "Waiter",
    icon: Utensils,
    description: "See tables and floor availability",
  },
  {
    role: "kitchen",
    name: "Kitchen",
    icon: ChefHat,
    description: "View the kitchen ticket board",
  },
  {
    role: "admin",
    name: "Admin",
    icon: LayoutDashboard,
    description: "Browse the menu and tables",
  },
] as const;

function FloorIllustration() {
  return (
    <div className="floor-illustration" aria-hidden="true">
      <div className="plan-room">
        {Array.from({ length: 9 }, (_, i) => (
          <i key={i} className={"plan-table table-" + i}>
            <b />
          </i>
        ))}
      </div>
    </div>
  );
}

export function Entry() {
  const config = useConfig();
  const [staffOpen, setStaffOpen] = useState(false);
  const [method, setMethod] = useState<"password" | "pin">("password");
  const [pending, setPending] = useState<Role | "staff" | null>(null);
  const [error, setError] = useState("");

  async function login(input: Schemas["DemoLogin"] | Schemas["Login"]) {
    setError("");
    setPending("role" in input ? input.role : "staff");
    try {
      await signIn(input);
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Could not sign in. Try again.",
      );
    } finally {
      setPending(null);
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const identifier = String(data.get("identifier") || "").trim();
    const secret = String(data.get("secret") || "");
    void login(
      method === "pin"
        ? { identifier, pin: secret }
        : { identifier, password: secret },
    );
  }

  const showForm =
    staffOpen || config.data?.demo_mode === false || config.isError;
  return (
    <main className="entry-page">
      <article className="entry-panel">
        <header className="entry-identity">
          <div className="identity-content">
            <span className="brand-icon">
              <Utensils aria-hidden="true" />
            </span>
            <h1 tabIndex={-1}>OrderSir</h1>
            <p>Restaurant workspace</p>
          </div>
          <FloorIllustration />
        </header>
        <div className="entry-body">
          {config.data?.demo_mode && (
            <section aria-labelledby="role-heading">
              <div className="entry-section-head">
                <div>
                  <h2 id="role-heading">Choose a role</h2>
                  <p>Enter the demo restaurant.</p>
                </div>
                <ArrowDownRight size={24} aria-hidden="true" />
              </div>
              <div className="role-list">
                {roles.map(({ role, name, description, icon: Icon }) => (
                  <button
                    key={role}
                    className={"role-choice role-" + role}
                    aria-label={name}
                    disabled={!!pending}
                    onClick={() => void login({ role })}
                  >
                    <span className="role-icon">
                      <Icon aria-hidden="true" size={23} />
                    </span>
                    <span className="role-text">
                      <strong>{name}</strong>
                      <small>
                        {pending === role ? "Opening workspace…" : description}
                      </small>
                    </span>
                    <ArrowRight size={20} aria-hidden="true" />
                  </button>
                ))}
              </div>
            </section>
          )}
          {config.isPending && <p role="status">Checking service settings…</p>}
          {config.isError && (
            <div className="inline-error" role="alert">
              Service settings unavailable.{" "}
              <button onClick={() => void config.refetch()}>Retry</button>
            </div>
          )}
          <section className="staff-section">
            {config.data?.demo_mode ? (
              <button
                className="staff-toggle"
                aria-expanded={staffOpen}
                aria-controls="staff-form"
                onClick={() => setStaffOpen(!staffOpen)}
              >
                <KeyRound size={18} aria-hidden="true" /> Staff sign-in{" "}
                <ChevronDown
                  size={18}
                  aria-hidden="true"
                  className={staffOpen ? "turn" : ""}
                />
              </button>
            ) : (
              showForm && <h2>Staff sign-in</h2>
            )}
            {showForm && (
              <form id="staff-form" onSubmit={submit}>
                <label>
                  Staff ID
                  <input name="identifier" autoComplete="username" required />
                </label>
                <fieldset className="auth-method">
                  <legend>Sign-in method</legend>
                  {(["password", "pin"] as const).map((choice) => (
                    <label key={choice}>
                      <input
                        type="radio"
                        name="method"
                        value={choice}
                        checked={method === choice}
                        onChange={() => setMethod(choice)}
                      />
                      {choice === "pin" ? "Use PIN" : "Use password"}
                    </label>
                  ))}
                </fieldset>
                <label>
                  {method === "pin" ? "PIN" : "Password"}
                  <input
                    key={method}
                    type="password"
                    name="secret"
                    inputMode={method === "pin" ? "numeric" : undefined}
                    autoComplete="current-password"
                    required
                  />
                </label>
                <button className="primary" type="submit" disabled={!!pending}>
                  {pending === "staff" ? "Signing in…" : "Sign in"}
                  <ArrowRight size={18} />
                </button>
              </form>
            )}
          </section>
          {error && (
            <p className="inline-error" role="alert">
              {error}
            </p>
          )}
        </div>
      </article>
      {config.data && <ServiceNotices config={config.data} />}
    </main>
  );
}
