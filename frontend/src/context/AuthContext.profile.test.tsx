import {act, cleanup, renderHook} from "@testing-library/react";

import {afterEach, expect, test} from "vitest";

import {AuthProvider, useAuth} from "./AuthContext";

import {updateAccessToken} from "../services/authSession";

// Generate a fake JWT for testing
function token(userId: number, firstName?: string) {
  const payload = JSON.stringify({
    user_id: userId,
    first_name: firstName,
  });

  return `header.${btoa(payload)}.signature`;
}

afterEach(() => {
  cleanup();

  localStorage.clear();
});

test("preserves display data on refresh and isolates users with the same name", () => {
  const {result} = renderHook(() => useAuth(), {
    wrapper: AuthProvider,
  });

  // Login as the first user
  act(() => {
    result.current.login(token(1, "Ahmed"), "refresh-a");
  });

  // Complete onboarding
  act(() => {
    result.current.completeOnboardingState();
  });

  // Refresh token without first_name
  act(() => {
    updateAccessToken(token(1));
  });

  expect(result.current.userName).toBe("Ahmed");

  expect(result.current.hasSeenOnboarding).toBe(true);

  // Login as another user with the same first name
  act(() => {
    result.current.login(token(2, "Ahmed"), "refresh-b");
  });

  expect(result.current.hasSeenOnboarding).toBe(false);
});

test("updates the context after logout in another tab", () => {
  const {result} = renderHook(() => useAuth(), {
    wrapper: AuthProvider,
  });

  act(() => {
    result.current.login(token(1, "Ahmed"), "refresh-a");
  });

  // Simulate logout from another browser tab
  act(() => {
    localStorage.clear();

    window.dispatchEvent(
      new StorageEvent("storage", {
        key: null,
      }),
    );
  });

  expect(result.current.token).toBeNull();

  expect(result.current.userName).toBeNull();
});
