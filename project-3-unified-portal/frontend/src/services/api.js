export const APP_LINKS = {
    urlAppUrl: (
      import.meta.env.VITE_URL_APP_URL || "https://url.cloudevolutionaluc.com"
    ).replace(/\/$/, ""),
    emailAppUrl: (
      import.meta.env.VITE_EMAIL_APP_URL || "https://email.cloudevolutionaluc.com"
    ).replace(/\/$/, ""),
  };
  
  const URL_API_BASE = (
    import.meta.env.VITE_URL_API_URL || "https://url-api.cloudevolutionaluc.com/api"
  ).replace(/\/$/, "");
  
  const EMAIL_API_BASE = (
    import.meta.env.VITE_EMAIL_API_URL || "https://email-api.cloudevolutionaluc.com"
  )
    .replace(/\/$/, "")
    .replace(/\/api$/, "");
  
  export function getDisplayHost(urlStr) {
    try {
      return new URL(urlStr).host;
    } catch {
      return urlStr;
    }
  }
  
  async function fetchJsonWithTimeout(url, timeoutMs = 6000) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const res = await fetch(url, { signal: controller.signal });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      return await res.json();
    } finally {
      clearTimeout(timer);
    }
  }
  
  export async function fetchAllServicesHealth() {
    const [urlRes, emailRes] = await Promise.allSettled([
      fetchJsonWithTimeout(`${URL_API_BASE}/health`),
      fetchJsonWithTimeout(`${EMAIL_API_BASE}/health`),
    ]);
  
    return {
      url:
        urlRes.status === "fulfilled"
          ? { online: urlRes.value?.status === "ok", data: urlRes.value }
          : { online: false, data: null },
      email:
        emailRes.status === "fulfilled"
          ? { online: emailRes.value?.status === "ok", data: emailRes.value }
          : { online: false, data: null },
    };
  }
  
  function encodeUtf8Base64(text) {
    const bytes = new TextEncoder().encode(text);
    let binary = "";
    bytes.forEach((b) => {
      binary += String.fromCharCode(b);
    });
    return btoa(binary);
  }
  
  export function buildUrlRedirect(targetUrl) {
    const clean = (targetUrl || "").trim();
    if (!clean) return APP_LINKS.urlAppUrl;
    return `${APP_LINKS.urlAppUrl}/?url=${encodeURIComponent(clean)}`;
  }
  
  export function buildEmailRedirect(rawText) {
    const clean = (rawText || "").trim();
    if (!clean) return APP_LINKS.emailAppUrl;
    const payloadJson = JSON.stringify({ subject: "", body: clean });
    const encoded = encodeURIComponent(encodeUtf8Base64(payloadJson));
    return `${APP_LINKS.emailAppUrl}/#payload=${encoded}&auto=1`;
  }