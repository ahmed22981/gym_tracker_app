import {describe, test, expect, beforeEach, afterEach, vi} from "vitest";

import {api} from "./client";
import {createSession} from "./workouts";
import {createCustomMeal} from "./nutrition";

// Mock Axios
vi.mock("axios", () => {
  return {
    default: {
      create: vi.fn(() => ({
        interceptors: {
          request: {use: vi.fn()},
          response: {use: vi.fn()},
        },

        post: vi.fn((url: string) => {
          if (url === "/nutrition/custom-meals/") {
            return Promise.resolve({
              data: {
                id: "123",
                name: "Oats",
              },
            });
          }

          return Promise.reject(new Error("Network Error"));
        }),

        get: vi.fn().mockResolvedValue({data: []}),

        patch: vi.fn().mockResolvedValue({data: {}}),

        delete: vi.fn().mockResolvedValue({data: {}}),
      })),
    },
  };
});

// Reset test state before each test
beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
});

// Restore global objects after each test
afterEach(() => {
  vi.unstubAllGlobals();
});

// ==================== Offline Safety Tests ====================

describe("API Client Offline Safety", () => {
  test("does not create a fake session while offline", async () => {
    vi.stubGlobal("navigator", {
      onLine: false,
    });

    const payload = {
      name: "Leg Day",
    };

    await expect(createSession(payload)).rejects.toThrow("Network Error");

    expect(localStorage.getItem("gym_offline_queue")).toBeNull();
  });

  test("preserves existing legacy offline requests", async () => {
    vi.stubGlobal("navigator", {
      onLine: false,
    });

    const legacyQueue = JSON.stringify([
      {
        url: "/sessions/",
        method: "POST",
        data: {
          name: "Unsynced Workout",
        },
      },
    ]);

    localStorage.setItem("gym_offline_queue", legacyQueue);

    await expect(
      createSession({
        name: "New Workout",
      }),
    ).rejects.toThrow("Network Error");

    expect(localStorage.getItem("gym_offline_queue")).toBe(legacyQueue);
  });
});

// ==================== Nutrition API Tests ====================

describe("API Client Nutrition Logic", () => {
  test("createCustomMeal sends correct POST request", async () => {
    vi.stubGlobal("navigator", {
      onLine: true,
    });

    const payload = {
      name: "Oats",
      calories: 300,
      protein: 10,
      carbs: 50,
      fats: 5,
    };

    const result = await createCustomMeal(payload);

    expect(api.post).toHaveBeenCalledTimes(1);

    expect(api.post).toHaveBeenCalledWith("/nutrition/custom-meals/", payload);

    expect(result.id).toBe("123");
    expect(result.name).toBe("Oats");
  });
});
