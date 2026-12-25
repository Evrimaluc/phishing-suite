const API_BASE_URL = (
    import.meta.env.VITE_API_URL || "https://url-api.cloudevolutionaluc.com/api"
  ).replace(/\/$/, "");
  
  export const APP_LINKS = {
    portalUrl: import.meta.env.VITE_PORTAL_URL || "",
    emailAppUrl: import.meta.env.VITE_EMAIL_APP_URL || "",
    apiHostLabel: API_BASE_URL.replace(/^https?:\/\//, "").replace(/\/api$/, ""),
  };
  
  async function request(path, options = {}, timeoutMs = 15000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
  
    try {
      const response = await fetch(`${API_BASE_URL}${path}`, {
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
        throw new Error("Sunucu yanıt vermedi (zaman aşımı). Ev sunucusunun açık olduğundan emin olun.");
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
    return request("/model-info", { method: "GET" }, 6000);
  }
  
  export function predictUrl(url) {
    return request(
      "/predict",
      {
        method: "POST",
        body: JSON.stringify({ url }),
      },
      15000
    );
  }
  
  export function fetchHistory(limit = 6) {
    return request(`/history?limit=${limit}`, { method: "GET" }, 8000);
  }