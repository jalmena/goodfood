import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./app/App";
import "./design-system/app.css";

// A new version takes over as soon as the browser has fetched it, and the page then loads it. Left alone, a
// page the phone had kept would go on being the old one, talking to a server that has moved on. A page no
// earlier version was serving has nothing to load again.
if ("serviceWorker" in navigator && navigator.serviceWorker.controller) {
  navigator.serviceWorker.addEventListener("controllerchange", () => window.location.reload());
}

const root = document.getElementById("root");
if (root) {
  createRoot(root).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
}
