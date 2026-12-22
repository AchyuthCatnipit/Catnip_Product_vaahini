import axios from "axios";

// The login token is kept in localStorage so every tab of this browser shares the login.
// Logging out (in any tab) removes it everywhere.
export const TOKEN_KEY = "vaahini.token";
export const getToken = () => {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
};
export const setToken = (t) => {
  try {
    if (t) localStorage.setItem(TOKEN_KEY, t);
    else localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem("token"); // clean up the old per-tab token
  } catch {
    /* storage blocked - ignore */
  }
};

// All calls go to /api/... (Vite forwards them to FastAPI on port 8000)
const api = axios.create({ baseURL: "/api" });

// Add the login token to every request
api.interceptors.request.use((config) => {
  const token = getToken();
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
      setToken(null);
      if (!window.location.pathname.startsWith("/login"))
        window.location.href = "/login";
    }
    return Promise.reject(err);
  },
);

export const errorText = (e) => e.response?.data?.detail || e.message;
export default api;
