import {describe, test, expect, beforeEach, afterEach, vi} from "vitest";
import axios, {AxiosError} from "axios";
import {api} from "./client";

const originalAdapter = api.defaults.adapter;

const publicEndpoints = ["/token/", "/register/", "/google/"];

describe("Public Authentication Endpoints", () => {
  beforeEach(() => {
    localStorage.clear();

    localStorage.setItem("access_token", "old-access-token");

    localStorage.setItem("refresh_token", "old-refresh-token");

    api.defaults.adapter = async (config) => {
      const response = {
        data: {
          detail: "Authentication failed",
        },
        status: 401,
        statusText: "Unauthorized",
        headers: {},
        config,
      };

      throw new AxiosError(
        "Unauthorized",
        "ERR_BAD_REQUEST",
        config,
        undefined,
        response,
      );
    };
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;

    localStorage.clear();

    vi.restoreAllMocks();
  });

  test.each(publicEndpoints)(
    "%s does not trigger token refresh on 401",
    async (endpoint) => {
      const refreshSpy = vi
        .spyOn(axios, "post")
        .mockRejectedValue(new AxiosError("Network Error"));

      const error = await api.post(endpoint, {}).catch((err) => err);

      expect(refreshSpy).not.toHaveBeenCalled();

      expect(error.response?.status).toBe(401);
    },
  );

  test.each(publicEndpoints)(
    "%s does not attach an old access token",
    async (endpoint) => {
      vi.spyOn(axios, "post").mockRejectedValue(
        new AxiosError("Network Error"),
      );

      const requestSpy = vi.fn();

      api.defaults.adapter = async (config) => {
        requestSpy(config.headers.get("Authorization"));

        return {
          data: {},
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      };

      await api.post(endpoint, {});

      expect(requestSpy).toHaveBeenCalledTimes(1);

      expect(requestSpy.mock.calls[0][0]).toBeFalsy();
    },
  );
});
describe("Concurrent Token Refresh", () => {
  beforeEach(() => {
    localStorage.clear();

    localStorage.setItem("access_token", "expired-access-token");
    localStorage.setItem("refresh_token", "valid-refresh-token");
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;

    localStorage.clear();

    vi.restoreAllMocks();
  });

  test("refreshes the token only once for concurrent 401 responses", async () => {
    const refreshSpy = vi.spyOn(axios, "post").mockResolvedValue({
      data: {
        access: "new-access-token",
      },
    });

    const requestSpy = vi.fn();

    api.defaults.adapter = async (config) => {
      const authorization = config.headers.get("Authorization");

      requestSpy(config.url, authorization);

      if (authorization === "Bearer new-access-token") {
        return {
          data: {
            success: true,
          },
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      throw new AxiosError(
        "Unauthorized",
        "ERR_BAD_REQUEST",
        config,
        undefined,
        {
          data: {
            detail: "Token expired",
          },
          status: 401,
          statusText: "Unauthorized",
          headers: {},
          config,
        },
      );
    };

    const endpoints = [
      "/users/profile/",
      "/nutrition/summary/",
      "/nutrition/logs/",
      "/nutrition/custom-meals/",
    ];

    const responses = await Promise.all(
      endpoints.map((endpoint) => api.get(endpoint)),
    );

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(refreshSpy).toHaveBeenCalledWith(
      `${import.meta.env.VITE_API_URL}/token/refresh/`,
      {
        refresh: "valid-refresh-token",
      },
    );

    expect(responses).toHaveLength(4);

    for (const response of responses) {
      expect(response.status).toBe(200);
      expect(response.data.success).toBe(true);
    }

    expect(requestSpy).toHaveBeenCalledTimes(8);

    for (const endpoint of endpoints) {
      expect(requestSpy).toHaveBeenCalledWith(
        endpoint,
        "Bearer expired-access-token",
      );

      expect(requestSpy).toHaveBeenCalledWith(
        endpoint,
        "Bearer new-access-token",
      );
    }

    expect(localStorage.getItem("access_token")).toBe("new-access-token");

    expect(localStorage.getItem("refresh_token")).toBe("valid-refresh-token");
  });
});
describe("Authentication Failure and Race Conditions", () => {
  beforeEach(() => {
    localStorage.clear();

    localStorage.setItem("access_token", "expired-access-token");
    localStorage.setItem("refresh_token", "valid-refresh-token");

    api.defaults.adapter = async (config) => {
      const authorization = config.headers.get("Authorization");

      if (authorization === "Bearer new-access-token") {
        return {
          data: {success: true},
          status: 200,
          statusText: "OK",
          headers: {},
          config,
        };
      }

      throw new AxiosError(
        "Unauthorized",
        "ERR_BAD_REQUEST",
        config,
        undefined,
        {
          data: {detail: "Token expired"},
          status: 401,
          statusText: "Unauthorized",
          headers: {},
          config,
        },
      );
    };
  });

  afterEach(() => {
    api.defaults.adapter = originalAdapter;

    localStorage.clear();

    vi.restoreAllMocks();
  });

  test("preserves tokens when refresh fails due to network error", async () => {
    const refreshSpy = vi
      .spyOn(axios, "post")
      .mockRejectedValue(new AxiosError("Network Error", "ERR_NETWORK"));

    await expect(api.get("/sessions/")).rejects.toThrow("Network Error");

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBe("expired-access-token");

    expect(localStorage.getItem("refresh_token")).toBe("valid-refresh-token");
  });

  test("preserves tokens when refresh returns a server error", async () => {
    const serverError = new AxiosError(
      "Internal Server Error",
      "ERR_BAD_RESPONSE",
    );

    Object.assign(serverError, {
      response: {
        status: 500,
        data: {detail: "Internal Server Error"},
      },
    });

    const refreshSpy = vi.spyOn(axios, "post").mockRejectedValue(serverError);

    await expect(api.get("/sessions/")).rejects.toThrow(
      "Internal Server Error",
    );

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBe("expired-access-token");

    expect(localStorage.getItem("refresh_token")).toBe("valid-refresh-token");
  });

  test("does not restore tokens after logout during refresh", async () => {
    const refreshSpy = vi.spyOn(axios, "post").mockImplementation(async () => {
      // Simulate logout while refresh is pending
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");

      return {
        data: {
          access: "new-access-token",
        },
        status: 200,
        statusText: "OK",
        headers: {},
        config: {
          headers: new axios.AxiosHeaders(),
        },
      };
    });

    await expect(api.get("/sessions/")).rejects.toThrow(
      "Authentication session changed",
    );

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBeNull();
    expect(localStorage.getItem("refresh_token")).toBeNull();
  });

  test("does not overwrite tokens after switching accounts", async () => {
    const refreshSpy = vi.spyOn(axios, "post").mockImplementation(async () => {
      // Simulate another user logging in
      localStorage.setItem("access_token", "user-b-access-token");
      localStorage.setItem("refresh_token", "user-b-refresh-token");

      return {
        data: {
          access: "user-a-new-access-token",
        },
        status: 200,
        statusText: "OK",
        headers: {},
        config: {
          headers: new axios.AxiosHeaders(),
        },
      };
    });

    await expect(api.get("/sessions/")).rejects.toThrow(
      "Authentication session changed",
    );

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBe("user-b-access-token");

    expect(localStorage.getItem("refresh_token")).toBe("user-b-refresh-token");
  });

  test("reuses the latest access token when a late 401 arrives", async () => {
    const refreshSpy = vi
      .spyOn(axios, "post")
      .mockRejectedValue(new AxiosError("Unexpected refresh"));

    const requestSpy = vi.fn();

    api.defaults.adapter = async (config) => {
      const authorization = config.headers.get("Authorization");

      requestSpy(authorization);

      if (authorization === "Bearer expired-access-token") {
        // Another request already refreshed the token
        localStorage.setItem("access_token", "new-access-token");

        throw new AxiosError(
          "Unauthorized",
          "ERR_BAD_REQUEST",
          config,
          undefined,
          {
            data: {detail: "Token expired"},
            status: 401,
            statusText: "Unauthorized",
            headers: {},
            config,
          },
        );
      }

      return {
        data: {success: true},
        status: 200,
        statusText: "OK",
        headers: {},
        config,
      };
    };

    const response = await api.get("/sessions/");

    expect(response.status).toBe(200);

    expect(refreshSpy).not.toHaveBeenCalled();

    expect(requestSpy).toHaveBeenCalledTimes(2);

    expect(requestSpy).toHaveBeenNthCalledWith(
      1,
      "Bearer expired-access-token",
    );

    expect(requestSpy).toHaveBeenNthCalledWith(2, "Bearer new-access-token");
  });

  test("allows another refresh attempt after a previous failure", async () => {
    const refreshSpy = vi
      .spyOn(axios, "post")
      .mockRejectedValueOnce(new AxiosError("Network Error", "ERR_NETWORK"))
      .mockResolvedValueOnce({
        data: {
          access: "new-access-token",
        },
      });

    // First refresh attempt fails
    await expect(api.get("/sessions/")).rejects.toThrow("Network Error");

    // Second refresh attempt succeeds
    const response = await api.get("/sessions/");

    expect(refreshSpy).toHaveBeenCalledTimes(2);

    expect(response.status).toBe(200);
    expect(response.data.success).toBe(true);

    expect(localStorage.getItem("access_token")).toBe("new-access-token");

    expect(localStorage.getItem("refresh_token")).toBe("valid-refresh-token");
  });
});
