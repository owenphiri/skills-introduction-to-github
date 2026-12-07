// src/main.jsx — VoltexAI entrypoint
import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ensureAwake } from "./services/api";

// Start waking the API as soon as the site opens, so it's ready by the time
// someone submits the login or sign-up form.
ensureAwake().catch(() => {});

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);

// Register the PWA service worker (installable + offline shell)
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  });
}
