import { useQuery } from "@tanstack/react-query";
import { Database, Mic, ScanLine } from "lucide-react";
import { api } from "./api";
import type { components } from "./api.generated";

type Schemas = components["schemas"];

export function useConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: async ({ signal }) => {
      const { data } = await api.GET("/config", { signal });
      if (!data) throw new Error("Could not load service settings.");
      return data;
    },
  });
}

export function ServiceNotices({
  config,
}: {
  config: Schemas["ServiceConfig"];
}) {
  const services = [
    {
      label: "Speech",
      state: config.speech,
      icon: Mic,
      fallback: "Manual entry",
    },
    {
      label: "Extraction",
      state: config.extraction,
      icon: ScanLine,
      fallback: "Demo parser",
    },
    {
      label: "Storage",
      state: config.storage,
      icon: Database,
      fallback: "Local storage",
    },
  ];
  return (
    <section className="service-status" aria-label="Service status">
      <h2>Service status</h2>
      <div className="service-list">
        {services.map(({ label, state, icon: Icon, fallback }) => (
          <div className="service" key={label}>
            <Icon aria-hidden="true" size={17} />
            <div>
              <strong>
                {state.provider_status === "available"
                  ? state.active_backend
                  : fallback}
              </strong>
              <small>
                {label}{" "}
                {state.provider_status === "available"
                  ? "available"
                  : state.provider_status === "key_missing"
                    ? "key not set"
                    : "unavailable"}
              </small>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
