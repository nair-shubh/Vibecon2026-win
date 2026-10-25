import axios from "axios";

export const API = `${process.env.REACT_APP_BACKEND_URL}/api`;
export const api = axios.create({ baseURL: API, withCredentials: true });

export const errMsg = (e, fallback = "Something went wrong. Please try again.") => {
  // On 5xx the body often comes from an edge/CDN (e.g. Cloudflare error page JSON that happens to
  // include a `detail` field). Trust only our backend's own error copy on 4xx; fall back on 5xx.
  const status = e?.response?.status;
  if (typeof status === "number" && status >= 500) return fallback;
  const d = e?.response?.data?.detail;
  if (typeof d === "string") return d;
  if (d && typeof d === "object" && d.message) return d.message;
  return fallback;
};

export const formatBytes = (n) => {
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(0)} KB`;
  return `${(n / 1024 / 1024).toFixed(1)} MB`;
};
