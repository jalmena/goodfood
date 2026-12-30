import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, NavLink, Route, Routes } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { Ajustes } from "./Ajustes";
import { onSignedOut, Refused, type Account } from "./api";
import { Carta } from "./Carta";
import { Comensal } from "./Comensal";
import { Compra } from "./Compra";
import { Gate } from "./Cuenta";
import { Despensa } from "./Despensa";
import { Plato } from "./Plato";
import { Repaso } from "./Repaso";
import { es } from "./strings";
import "./app.css";

// A refusal is an answer, not a hiccup: asking again would get the same one.
const queries = new QueryClient({
  defaultOptions: { queries: { staleTime: 30_000, retry: (failures, error) => !(error instanceof Refused) && failures < 1 } },
});
// When the server stops recognising the session, the door closes and asks for the password again.
onSignedOut(() =>
  queries.setQueryData<Account>(["account"], (known) => known && { ...known, signed_in: false, name: null }),
);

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
        <Route path="/ajustes" element={<Ajustes />} />
        <Route path="/ajustes/comensal/:id" element={<Comensal />} />
        <Route path="/compra" element={<Compra />} />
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
          <Gate>
            <Shell />
          </Gate>
        </BrowserRouter>
      </QueryClientProvider>
    </StrictMode>,
  );
}
