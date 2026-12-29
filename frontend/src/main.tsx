import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Carta } from "./Carta";
import { Despensa } from "./Despensa";
import { Plato } from "./Plato";
import { Repaso } from "./Repaso";
import { es } from "./strings";
import "./app.css";

const queries = new QueryClient({ defaultOptions: { queries: { staleTime: 30_000, retry: 1 } } });

const tabs = [
  { to: "/", label: es.tabs.carta },
  { to: "/despensa", label: es.tabs.despensa },
  { to: "/compra", label: es.tabs.compra },
  { to: "/semana", label: es.tabs.semana },
];

/** A section that is planned and not built: it says so, and what will live there. */
function Later({ title, what }: { title: string; what: string }) {
  return (
    <main className="later">
      <h1>{title}</h1>
      <p>{what}</p>
      <p className="quiet">{es.later.notYet}</p>
    </main>
  );
}

function Shell() {
  return (
    <div className="app">
      <Routes>
        <Route path="/" element={<Carta />} />
        <Route path="/plato/:id" element={<Plato />} />
        <Route path="/despensa" element={<Despensa />} />
        <Route path="/despensa/repaso" element={<Repaso />} />
        <Route path="/compra" element={<Later title={es.tabs.compra} what={es.later.compra} />} />
        <Route path="/semana" element={<Later title={es.tabs.semana} what={es.later.semana} />} />
      </Routes>
      <nav className="tabs" aria-label={es.tabs.label}>
        {tabs.map((tab) => (
          <NavLink key={tab.to} to={tab.to} end={tab.to === "/"} className="tab">
            {tab.label}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <QueryClientProvider client={queries}>
        <BrowserRouter>
          <Shell />
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  );
}
