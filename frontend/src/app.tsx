import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { getHealth } from "./services/api";
const links = [
  ["/", "Overview"],
  ["/recordings", "Recordings"],
  ["/templates", "Templates"],
  ["/editing", "Edit video"],
  ["/jobs", "Editing jobs"],
  ["/exports", "Exports"],
  ["/settings", "Settings"],
] as const;
export function App({ children }: { children: ReactNode }) {
  const health = useQuery({
    queryKey: ["health"],
    queryFn: getHealth,
    retry: 1,
    refetchInterval: 30_000,
  });
  const label = health.isPending
    ? "Connecting..."
    : health.isError
      ? "Backend unavailable"
      : "Backend connected";
  return (
    <div className="shell">
      <aside>
        <b className="brand">
          OBS <span>CapCut</span> Bridge
        </b>
        <small>Local video workflow</small>
        <nav>
          {links.map(([to, label]) => (
            <Link key={to} to={to}>
              {label}
            </Link>
          ))}
        </nav>
        <footer>Local-first on Windows</footer>
      </aside>
      <section>
        <header>
          <span>Workspace</span>
          <span className={health.isError ? "status error" : "status"}>{label}</span>
        </header>
        {children}
      </section>
    </div>
  );
}
