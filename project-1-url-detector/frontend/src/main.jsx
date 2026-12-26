import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
import App from "./App.jsx";

const DEFAULT_DESKTOP_ZOOM = 1.25;
const MIN_ZOOM = 0.75;
const MAX_ZOOM = 1.75;
const ZOOM_STEP = 0.1;

function initResettableZoom() {
  const isDesktop = () => window.innerWidth >= 1024;
  let currentZoom = isDesktop() ? DEFAULT_DESKTOP_ZOOM : 1;

  const applyZoom = (value) => {
    currentZoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, Number(value.toFixed(2))));
    document.documentElement.style.zoom = String(currentZoom);
  };

  // Sayfa her açıldığında veya yenilendiğinde masaüstünde %125'e sıfırla
  applyZoom(currentZoom);

  // Ctrl + Mouse Tekerleği ile geçici büyütme / küçültme
  window.addEventListener(
    "wheel",
    (e) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      const delta = e.deltaY < 0 ? ZOOM_STEP : -ZOOM_STEP;
      applyZoom(currentZoom + delta);
    },
    { passive: false }
  );

  // Ctrl + (+ / - / 0) klavye kısayolları
  window.addEventListener("keydown", (e) => {
    if (!e.ctrlKey && !e.metaKey) return;
    if (e.key === "+" || e.key === "=" || e.code === "NumpadAdd") {
      e.preventDefault();
      applyZoom(currentZoom + ZOOM_STEP);
    } else if (e.key === "-" || e.code === "NumpadSubtract") {
      e.preventDefault();
      applyZoom(currentZoom - ZOOM_STEP);
    } else if (e.key === "0" || e.code === "Numpad0") {
      e.preventDefault();
      applyZoom(isDesktop() ? DEFAULT_DESKTOP_ZOOM : 1);
    }
  });
}

initResettableZoom();

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <App />
  </StrictMode>
);