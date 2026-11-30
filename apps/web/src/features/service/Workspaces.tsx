import { useRef, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Armchair,
  BookOpen,
  Check,
  ChefHat,
  CircleCheck,
  ClipboardList,
  Clock3,
  Grid2X2,
  Layers2,
  ReceiptText,
  Users,
} from "lucide-react";
import type { components } from "../../shared/api.generated";
import { readStaff } from "../entry/session";
import { useSearchParams } from "react-router";
import { OrderTicket, TableOrder, TableStart } from "./TableOrder";
import { useKitchenFeed } from "./kitchenFeed";
import "./orders.css";
import { TicketActions, TicketDetail } from "./TicketLifecycle";
import "./lifecycle.css";
import { ServiceNotices, useConfig } from "../../shared/ServiceNotices";

type Schema = components["schemas"];

function useTables() {
  return useQuery({
    queryKey: ["staff", "tables"],
    queryFn: ({ signal }) => readStaff("/tables", signal),
  });
}

function Heading({
  icon,
  children,
  subtitle,
}: {
  icon: ReactNode;
  children: ReactNode;
  subtitle: string;
}) {
  return (
    <header className="view-heading">
      <div className="view-icon">{icon}</div>
      <div>
        <h1 tabIndex={-1}>{children}</h1>
        <p>{subtitle}</p>
      </div>
    </header>
  );
}

function ReadState({
  loading,
  error,
  retry,
}: {
  loading: boolean;
  error: Error | null;
  retry: () => void;
}) {
  if (loading)
    return (
      <p role="status" className="read-state">
        Loading…
      </p>
    );
  if (error)
    return (
      <div className="read-state inline-error" role="alert">
        {error.message} <button onClick={retry}>Retry</button>
      </div>
    );
  return null;
}

const stateOf = (table: Schema["RestaurantTable"]) =>
  table.active_session_id ? "Occupied" : "Available";

export function Waiter() {
  const tables = useTables();
  const [selectedId, setSelectedId] = useState("");
  const selected = tables.data?.tables.find((table) => table.id === selectedId);
  const config = useConfig();
  const [params, setParams] = useSearchParams();
  const sessionId = params.get("session");
  if (sessionId)
    return (
      <TableOrder key={sessionId} id={sessionId} back={() => setParams({})} />
    );
  return (
    <div className="workspace waiter">
      <Heading icon={<Grid2X2 />} subtitle="Select a table to see its details.">
        Tables
      </Heading>
      <section className="floor-card">
        <div className="section-title">
          <h2>Floor plan</h2>
          {tables.data && (
            <span className="count-chip">
              {tables.data.tables.length}{" "}
              {tables.data.tables.length === 1 ? "table" : "tables"}
            </span>
          )}
        </div>
        <ReadState
          loading={tables.isPending}
          error={tables.error}
          retry={() => void tables.refetch()}
        />
        {tables.data &&
          (tables.data.tables.length ? (
            <div className="floor-grid" aria-label="Restaurant tables">
              {tables.data.tables.map((table) => (
                <button
                  key={table.id}
                  className={
                    "map-table" + (table.active_session_id ? " occupied" : "")
                  }
                  aria-label={`Table ${table.label}, ${stateOf(table).toLowerCase()}`}
                  aria-pressed={table.id === selectedId}
                  onClick={() => setSelectedId(table.id)}
                >
                  <span className="map-top">
                    <span className="table-code">{table.label}</span>
                    {table.id === selectedId && <Check size={15} />}
                  </span>
                  <span className="table-status">{stateOf(table)}</span>
                </button>
              ))}
            </div>
          ) : (
            <p className="read-state">No tables in this restaurant.</p>
          ))}
        <div className="floor-legend">
          <span>
            <i />
            Available
          </span>
          <span>
            <i />
            Occupied
          </span>
          <span>
            <i />
            Selected
          </span>
        </div>
      </section>
      {selected && (
        <TableStart
          key={selected.id}
          table={selected}
          onOpen={(id) => setParams({ session: id })}
        />
      )}
      {config.data && <ServiceNotices config={config.data} />}
    </div>
  );
}

const lanes = [
  { status: "new", label: "New", icon: ReceiptText },
  { status: "preparing", label: "Preparing", icon: Clock3 },
  { status: "ready", label: "Ready", icon: CircleCheck },
] as const;

export function Kitchen() {
  const [active, setActive] = useState<"new" | "preparing" | "ready">("new");
  const [showHistory, setShowHistory] = useState(false);
  const [detailId, setDetailId] = useState("");
  const trigger = useRef<HTMLButtonElement | null>(null);
  const queue = useQuery({
    queryKey: ["staff", "kitchen"],
    queryFn: ({ signal }) => readStaff("/kitchen/orders", signal),
  });
  const connection = useKitchenFeed();
  const detail = queue.data?.tickets.find((ticket) => ticket.id === detailId);
  function ticketCard(ticket: Schema["Ticket"]) {
    return (
      <OrderTicket ticket={ticket} key={ticket.id}>
        <TicketActions
          ticket={ticket}
          onOpen={() => {
            trigger.current = document.activeElement as HTMLButtonElement;
            setDetailId(ticket.id);
          }}
        />
      </OrderTicket>
    );
  }
  return (
    <div className="workspace kitchen">
      <Heading icon={<ChefHat />} subtitle={connection}>
        Kitchen
      </Heading>
      <ReadState
        loading={queue.isPending}
        error={queue.error}
        retry={() => void queue.refetch()}
      />
      {queue.data && (
        <>
          <div className="board-views">
            <button
              aria-pressed={!showHistory}
              onClick={() => setShowHistory(false)}
            >
              Active tickets
            </button>
            <button
              aria-pressed={showHistory}
              onClick={() => setShowHistory(true)}
            >
              History
            </button>
          </div>
          {showHistory ? (
            <section className="ticket-history">
              <h2>Served tickets</h2>
              {queue.data.tickets.some((t) => t.status === "served") ? (
                queue.data.tickets
                  .filter((t) => t.status === "served")
                  .map(ticketCard)
              ) : (
                <p>No served tickets.</p>
              )}
            </section>
          ) : (
            <>
              <div className="lane-switch" aria-label="Ticket stage">
                {lanes.map(({ status, label }) => (
                  <button
                    key={status}
                    onClick={() => setActive(status)}
                    aria-pressed={active === status}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div className="lanes">
                {lanes.map(({ status, label, icon: Icon }) => {
                  const tickets = queue.data.tickets.filter(
                    (ticket) => ticket.status === status,
                  );
                  return (
                    <section
                      className={`lane ${status} ${active === status ? "active" : ""}`}
                      key={status}
                      aria-label={`${label} tickets`}
                    >
                      <header>
                        <Icon size={19} />
                        <h2>{label}</h2>
                        <span>{tickets.length}</span>
                      </header>
                      {tickets.length ? (
                        tickets.map(ticketCard)
                      ) : (
                        <div className="empty-lane">
                          <ReceiptText size={32} strokeWidth={1.4} />
                          <h3>No {status} tickets</h3>
                          <p>
                            {status === "new"
                              ? "Confirmed orders appear here."
                              : status === "preparing"
                                ? "Tickets appear here during prep."
                                : "Finished tickets appear here."}
                          </p>
                        </div>
                      )}
                    </section>
                  );
                })}
              </div>
            </>
          )}
          {detail && (
            <TicketDetail
              ticket={detail}
              onClose={() => {
                setDetailId("");
                requestAnimationFrame(() => {
                  if (trigger.current?.isConnected) trigger.current.focus();
                  else
                    document
                      .querySelector<HTMLButtonElement>(".board-views button")
                      ?.focus();
                });
              }}
            />
          )}
        </>
      )}
    </div>
  );
}

const currency = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

export function Admin() {
  const tables = useTables();
  const menu = useQuery({
    queryKey: ["staff", "menu"],
    queryFn: ({ signal }) => readStaff("/menu/items", signal),
  });
  const config = useConfig();
  return (
    <div className="workspace admin">
      <Heading
        icon={<Layers2 />}
        subtitle="A read-only view of your restaurant."
      >
        Admin
      </Heading>
      <div className="metrics">
        <section className="metric lead">
          <BookOpen />
          <h2>Menu items</h2>
          <strong>{menu.data?.items.length ?? "—"}</strong>
        </section>
        <section className="metric">
          <Grid2X2 />
          <h2>Dining tables</h2>
          <strong>{tables.data?.tables.length ?? "—"}</strong>
        </section>
        <section className="metric">
          <Users />
          <h2>Total seats</h2>
          <strong>
            {tables.data?.tables.reduce(
              (sum, table) => sum + table.capacity,
              0,
            ) ?? "—"}
          </strong>
        </section>
      </div>
      <div className="admin-lists">
        <section className="list-card">
          <div className="section-title">
            <h2>Menu</h2>
            <ClipboardList size={20} />
          </div>
          <ReadState
            loading={menu.isPending}
            error={menu.error}
            retry={() => void menu.refetch()}
          />
          <ul>
            {menu.data?.items.map((item) => (
              <li key={item.id}>
                <div>
                  <strong>{item.name}</strong>
                  <small>
                    {item.category}
                    {item.available ? "" : " · Unavailable"}
                  </small>
                </div>
                <span>{currency.format(item.price_paise / 100)}</span>
              </li>
            ))}
          </ul>
          {menu.data?.items.length === 0 && (
            <p className="read-state">No menu items in this restaurant.</p>
          )}
        </section>
        <section className="list-card">
          <div className="section-title">
            <h2>Tables</h2>
            <Armchair size={20} />
          </div>
          <ReadState
            loading={tables.isPending}
            error={tables.error}
            retry={() => void tables.refetch()}
          />
          <ul>
            {tables.data?.tables.map((table) => (
              <li key={table.id}>
                <div>
                  <strong>Table {table.label}</strong>
                  <small>{table.capacity} seats</small>
                </div>
                <span className="count-chip">{stateOf(table)}</span>
              </li>
            ))}
          </ul>
          {tables.data?.tables.length === 0 && (
            <p className="read-state">No tables in this restaurant.</p>
          )}
        </section>
      </div>
      {config.data && <ServiceNotices config={config.data} />}
    </div>
  );
}
