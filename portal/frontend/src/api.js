import axios from "axios";

// All calls go to /api/... (Vite forwards them to FastAPI on port 8000)
const api = axios.create({ baseURL: "/api" });

// Add the login token to every request
api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// If the session expired, go back to the login page
api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (
      err.response?.status === 401 &&
      !err.config.url.includes("/auth/login")
    ) {
      sessionStorage.removeItem("token");
      window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);

export const errorText = (e) => e.response?.data?.detail || e.message;
export default api;
