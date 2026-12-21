import {renderHook, act, cleanup} from "@testing-library/react";
import {describe, test, expect, beforeEach, afterEach, vi} from "vitest";
import axios, {AxiosError} from "axios";

import {AuthProvider, useAuth} from "./AuthContext";
import {api} from "../api/client";

const originalAdapter = api.defaults.adapter;
const originalPath = window.location.pathname;

const oldAccessToken = "header.eyJmaXJzdF9uYW1lIjoiQWhtZWQifQ==.signature";

const newAccessToken = "header.eyJmaXJzdF9uYW1lIjoiQWhtZWQifQ==.newsignature";

describe("Authentication State Synchronization", () => {
  beforeEach(() => {
    localStorage.clear();

    localStorage.setItem("access_token", oldAccessToken);
    localStorage.setItem("refresh_token", "valid-refresh-token");

    window.history.replaceState({}, "", "/login");

    api.defaults.adapter = async (config) => {
      const authorization = config.headers.get("Authorization");

      if (authorization === `Bearer ${newAccessToken}`) {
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
  });

  afterEach(() => {
    cleanup();

    api.defaults.adapter = originalAdapter;

    localStorage.clear();

    window.history.replaceState({}, "", originalPath);

    vi.restoreAllMocks();
  });

  test("initializes authentication state from localStorage", () => {
    const {result} = renderHook(() => useAuth(), {
      wrapper: AuthProvider,
    });

    expect(result.current.token).toBe(oldAccessToken);

    expect(result.current.userName).toBe("Ahmed");
  });

  test("updates AuthContext when Axios refreshes the access token", async () => {
    const refreshSpy = vi.spyOn(axios, "post").mockResolvedValue({
      data: {
        access: newAccessToken,
      },
    });

    const {result} = renderHook(() => useAuth(), {
      wrapper: AuthProvider,
    });

    expect(result.current.token).toBe(oldAccessToken);

    await act(async () => {
      await api.get("/sessions/");
    });

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBe(newAccessToken);

    expect(result.current.token).toBe(newAccessToken);

    expect(result.current.userName).toBe("Ahmed");
  });

  test("clears AuthContext when refresh token is rejected", async () => {
    const refreshError = new AxiosError(
      "Invalid refresh token",
      "ERR_BAD_REQUEST",
    );

    Object.assign(refreshError, {
      response: {
        status: 401,
        data: {
          detail: "Token is invalid or expired",
        },
      },
    });

    const refreshSpy = vi.spyOn(axios, "post").mockRejectedValue(refreshError);

    const {result} = renderHook(() => useAuth(), {
      wrapper: AuthProvider,
    });

    expect(result.current.token).toBe(oldAccessToken);

    await act(async () => {
      await expect(api.get("/sessions/")).rejects.toThrow(
        "Invalid refresh token",
      );
    });

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(localStorage.getItem("access_token")).toBeNull();

    expect(localStorage.getItem("refresh_token")).toBeNull();

    expect(result.current.token).toBeNull();

    expect(result.current.userName).toBeNull();

    expect(result.current.hasSeenOnboarding).toBe(false);
  });

  test("preserves AuthContext when refresh fails due to network error", async () => {
    const refreshSpy = vi
      .spyOn(axios, "post")
      .mockRejectedValue(new AxiosError("Network Error", "ERR_NETWORK"));

    const {result} = renderHook(() => useAuth(), {
      wrapper: AuthProvider,
    });

    await act(async () => {
      await expect(api.get("/sessions/")).rejects.toThrow("Network Error");
    });

    expect(refreshSpy).toHaveBeenCalledTimes(1);

    expect(result.current.token).toBe(oldAccessToken);

    expect(result.current.userName).toBe("Ahmed");

    expect(localStorage.getItem("access_token")).toBe(oldAccessToken);

    expect(localStorage.getItem("refresh_token")).toBe("valid-refresh-token");
  });

  test("removes an old refresh token when logging in without a new one", () => {
    const {result} = renderHook(() => useAuth(), {
      wrapper: AuthProvider,
    });

    act(() => {
      result.current.login(newAccessToken);
    });

    expect(result.current.token).toBe(newAccessToken);

    expect(localStorage.getItem("access_token")).toBe(newAccessToken);

    expect(localStorage.getItem("refresh_token")).toBeNull();
  });
});
