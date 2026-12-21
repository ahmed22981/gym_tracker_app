import axios, {type InternalAxiosRequestConfig} from "axios";

import {
  getAccessToken,
  getRefreshToken,
  getSessionVersion,
  logout,
  updateAccessToken,
} from "../services/authSession";

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

// Public authentication endpoints
const PUBLIC_AUTH_ENDPOINTS = new Set([
  "/token/",
  "/token/refresh/",
  "/login/",
  "/register/",
  "/google/",
]);

function isPublicAuthEndpoint(url?: string) {
  if (!url) return false;

  const path = url.split(/[?#]/)[0];

  const normalizedPath = `/${path.replace(/^\/+|\/+$/g, "")}/`;

  return PUBLIC_AUTH_ENDPOINTS.has(normalizedPath);
}

// Authentication request configuration
interface AuthRequestConfig extends InternalAxiosRequestConfig {
  _retry?: boolean;
  _sessionVersion?: number;
}

// Shared refresh request
interface PendingRefresh {
  sessionVersion: number;
  promise: Promise<void>;
}

let pendingRefresh: PendingRefresh | null = null;

// Request a new access token
async function refreshAccessToken(refreshToken: string, version: number) {
  try {
    const response = await axios.post<{access: string}>(
      `${import.meta.env.VITE_API_URL}/token/refresh/`,
      {
        refresh: refreshToken,
      },
    );

    // Prevent old refresh responses from restoring a session
    if (version !== getSessionVersion()) {
      throw new Error("Authentication session changed");
    }

    const access = response.data.access;

    if (typeof access !== "string" || !access.trim()) {
      throw new Error("Invalid refresh response");
    }

    updateAccessToken(access);
  } catch (error: unknown) {
    if (
      version === getSessionVersion() &&
      axios.isAxiosError(error) &&
      error.response?.status === 401
    ) {
      logout();
    }

    throw error;
  }
}

// Share one refresh request within the same session
function refreshOnce(refreshToken: string, version: number): Promise<void> {
  if (pendingRefresh?.sessionVersion === version) {
    return pendingRefresh.promise;
  }

  const promise = refreshAccessToken(refreshToken, version).finally(() => {
    if (pendingRefresh?.promise === promise) {
      pendingRefresh = null;
    }
  });

  pendingRefresh = {
    sessionVersion: version,
    promise,
  };

  return promise;
}

// Request interceptor
api.interceptors.request.use((config: AuthRequestConfig) => {
  if (isPublicAuthEndpoint(config.url)) {
    config.headers.delete("Authorization");

    return config;
  }

  const version = getSessionVersion();

  if (config._retry && config._sessionVersion !== version) {
    throw new Error("Authentication session changed");
  }

  config._sessionVersion = version;

  const token = getAccessToken();

  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  } else {
    config.headers.delete("Authorization");
  }

  return config;
});

// Response interceptor
api.interceptors.response.use(
  (response) => response,

  async (error) => {
    const request: AuthRequestConfig | undefined = error.config;

    if (
      !request ||
      error.response?.status !== 401 ||
      request._retry ||
      isPublicAuthEndpoint(request.url)
    ) {
      throw error;
    }

    const version = getSessionVersion();

    if (request._sessionVersion !== version) {
      throw error;
    }

    request._retry = true;

    const access = getAccessToken();

    // Another request may have already refreshed the token
    if (access && request.headers.get("Authorization") !== `Bearer ${access}`) {
      return api(request);
    }

    const refresh = getRefreshToken();

    if (!refresh) {
      logout();

      throw error;
    }

    await refreshOnce(refresh, version);

    if (version !== getSessionVersion()) {
      throw error;
    }

    return api(request);
  },
);
