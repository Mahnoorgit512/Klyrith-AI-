
import axios from "axios";

export const AUTH_TOKEN_KEY = "klyrith_access_token";
export const AUTH_USER_KEY = "klyrith_user";

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "http://127.0.0.1:8000",
  timeout: 600000,
  headers: {
    "Content-Type": "application/json",
  },
});

// Read the saved authentication token.
export const getAuthToken = () => {
  return localStorage.getItem(AUTH_TOKEN_KEY);
};

// Save the authentication token.
export const setAuthToken = (token) => {
  if (!token) return;

  localStorage.setItem(AUTH_TOKEN_KEY, token);
};

// Clear the authentication session.
export const clearAuthSession = () => {
  localStorage.removeItem(AUTH_TOKEN_KEY);
  localStorage.removeItem(AUTH_USER_KEY);

  delete api.defaults.headers.common.Authorization;
};

// Automatically attach JWT to API requests.
api.interceptors.request.use(
  (config) => {
    const token = getAuthToken();

    config.headers = config.headers || {};

    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    } else {
      delete config.headers.Authorization;
    }

    // Axios/browser must generate the multipart boundary.
    if (
      typeof FormData !== "undefined" &&
      config.data instanceof FormData
    ) {
      delete config.headers["Content-Type"];
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Handle expired or invalid authentication.
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error.response?.status;
    const requestUrl = error.config?.url || "";

    const isAuthRequest =
      requestUrl.includes("/auth/login") ||
      requestUrl.includes("/auth/signup");

    if (status === 401 && !isAuthRequest) {
      clearAuthSession();

      window.dispatchEvent(
        new Event("klyrith:unauthorized")
      );
    }

    return Promise.reject(error);
  }
);

export default api;
