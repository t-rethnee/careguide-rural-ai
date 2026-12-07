import axios from "axios";

const api = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8000",
});

// Automatically attach JWT token to requests
api.interceptors.request.use(
  (config) => {
    const token = sessionStorage.getItem("access_token");

    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Clear stale client authentication after an unauthorized protected request.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const config = error.config;
    const requestPath = (config?.url || "").split("?")[0];
    const isLoginRequest = /\/api\/auth\/login\/?$/.test(requestPath);
    const authorization =
      config?.headers?.Authorization ||
      config?.headers?.authorization ||
      config?.headers?.get?.("Authorization");
    const storedToken = sessionStorage.getItem("access_token");
    const requestUsesStoredToken = authorization === `Bearer ${storedToken}`;

    if (
      error.response?.status === 401 &&
      !isLoginRequest &&
      storedToken &&
      requestUsesStoredToken
    ) {
      sessionStorage.removeItem("access_token");
      window.dispatchEvent(new Event("careguide:unauthorized"));
    }

    return Promise.reject(error);
  }
);

export default api;
