const RAW_API_URL = (
    import.meta.env.VITE_API_URL || "https://email-api.cloudevolutionaluc.com"
  )
    .replace(/\/$/, "")
    .replace(/\/api$/, "");
  
  export const APP_LINKS = {
    portalUrl: (import.meta.env.VITE_PORTAL_URL || "").trim(),
    urlAppUrl: (
      import.meta.env.VITE_URL_APP_URL || "https://isitphishing.cloudevolutionaluc.com"
    ).trim(),
    apiHostLabel: RAW_API_URL.replace(/^https?:\/\//, ""),
  };
  
  async function request(path, options = {}, timeoutMs = 15000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
  
    try {
      const response = await fetch(`${RAW_API_URL}${path}`, {
        ...options,
        signal: controller.signal,
        headers: {
          "Content-Type": "application/json",
          ...(options.headers || {}),
        },
      });
  
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || `Sunucu hatası (HTTP ${response.status})`);
      }
      return data;
    } catch (err) {
      if (err.name === "AbortError") {
        throw new Error(
          "Sunucu yanıt vermedi (zaman aşımı). Ev sunucusunun açık olduğundan emin olun."
        );
      }
      throw err;
    } finally {
      clearTimeout(timer);
    }
  }
  
  export function fetchHealth() {
    return request("/health", { method: "GET" }, 6000);
  }
  
  export function fetchModelInfo() {
    return request("/api/model-info", { method: "GET" }, 6000);
  }
  
  export function predictEmail({ subject, body }) {
    return request(
      "/api/predict",
      {
        method: "POST",
        body: JSON.stringify({ subject, body }),
      },
      20000
    );
  }
  
  export function fetchHistory(limit = 6) {
    return request(`/api/history?limit=${limit}`, { method: "GET" }, 8000);
  }