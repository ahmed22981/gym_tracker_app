const ACCESS = "access_token";
const REFRESH = "refresh_token";
const PROFILE = "gym_session_profile";

interface Claims {
  user_id?: string | number;
  first_name?: string;
  has_seen_onboarding?: boolean;
}

interface Profile {
  id: string | null;
  name: string | null;
  seen: boolean;
}

// Decode JWT payload for display purposes only.
// Django handles token verification.
function readClaims(token: string): Claims {
  try {
    const payload = token
      .split(".")[1]
      .replace(/-/g, "+")
      .replace(/_/g, "/");

    const bytes = Uint8Array.from(atob(payload), (char) =>
      char.charCodeAt(0),
    );

    return JSON.parse(new TextDecoder().decode(bytes)) ?? {};
  } catch {
    return {};
  }
}

// Read user information from the access token
function readProfile(
  token: string | null,
  saved: string | null,
): Profile {
  if (!token) {
    return {
      id: null,
      name: null,
      seen: false,
    };
  }

  const claims = readClaims(token);

  const id =
    claims.user_id == null ? null : String(claims.user_id);

  let previous: Profile | undefined;

  if (id && saved) {
    try {
      const profile = JSON.parse(saved);

      if (profile?.id === id) {
        previous = profile;
      }
    } catch {
      // Ignore malformed display data.
    }
  }

  const name =
    typeof claims.first_name === "string" && claims.first_name;

  const fallback =
    typeof previous?.name === "string" && previous.name;

  return {
    id,
    name: name || fallback || "Athlete",
    seen:
      claims.has_seen_onboarding === true ||
      previous?.seen === true,
  };
}

// Token getters
export const getAccessToken = () =>
  localStorage.getItem(ACCESS);

export const getRefreshToken = () =>
  localStorage.getItem(REFRESH);

// Session version tracking
let lastRefresh = getRefreshToken();
let version = 0;

export function getSessionVersion() {
  const refresh = getRefreshToken();

  if (refresh !== lastRefresh) {
    lastRefresh = refresh;
    version += 1;
  }

  return version;
}

function newSession() {
  lastRefresh = getRefreshToken();
  version += 1;

  notify();
}

// Session subscribers
const listeners = new Set<() => void>();

function notify() {
  for (const listener of listeners) {
    listener();
  }
}

// Synchronize authentication changes across browser tabs
function onStorage(event: StorageEvent) {
  if (event.storageArea && event.storageArea !== localStorage) {
    return;
  }

  if (
    event.key === null ||
    [ACCESS, REFRESH, PROFILE].includes(event.key)
  ) {
    notify();
  }
}

// Subscribe React components to authentication changes
export function subscribe(listener: () => void) {
  listeners.add(listener);

  if (listeners.size === 1) {
    window.addEventListener("storage", onStorage);
  }

  return () => {
    listeners.delete(listener);

    if (!listeners.size) {
      window.removeEventListener("storage", onStorage);
    }
  };
}

// Create the authentication state snapshot
function makeSnapshot(
  token: string | null,
  saved: string | null,
  session: number,
) {
  return {
    token,
    saved,
    session,
    ...readProfile(token, saved),
  };
}

// React expects the same snapshot until data changes
let snapshot = makeSnapshot(null, null, 0);

export function getSnapshot() {
  const token = getAccessToken();
  const saved = localStorage.getItem(PROFILE);
  const session = getSessionVersion();

  if (
    token !== snapshot.token ||
    saved !== snapshot.saved ||
    session !== snapshot.session
  ) {
    snapshot = makeSnapshot(token, saved, session);
  }

  return snapshot;
}

// Start a new authentication session
export function login(access: string, refresh?: string) {
  const profile = readProfile(access, null);

  localStorage.removeItem(REFRESH);
  localStorage.removeItem(PROFILE);

  localStorage.setItem(ACCESS, access);

  if (refresh) {
    localStorage.setItem(REFRESH, refresh);
  }

  if (profile.id) {
    localStorage.setItem(PROFILE, JSON.stringify(profile));
  }

  newSession();
}

// Update the access token after a successful refresh
export function updateAccessToken(access: string) {
  const current = getSnapshot();

  const next = readProfile(access, current.saved);

  if (current.id && next.id !== current.id) {
    throw new Error("Authentication session changed");
  }

  // Preserve display data for existing sessions
  if (current.id && !current.saved) {
    const profile = {
      id: current.id,
      name: current.name,
      seen: current.seen,
    };

    localStorage.setItem(PROFILE, JSON.stringify(profile));
  }

  localStorage.setItem(ACCESS, access);

  notify();
}

// Clear the current authentication session
export function logout() {
  localStorage.removeItem(ACCESS);
  localStorage.removeItem(REFRESH);
  localStorage.removeItem(PROFILE);

  newSession();
}

// Update the current user's onboarding state
export function completeOnboardingState() {
  const current = getSnapshot();

  if (!current.token || current.seen) return;

  if (current.id) {
    const profile = {
      id: current.id,
      name: current.name,
      seen: true,
    };

    localStorage.setItem(PROFILE, JSON.stringify(profile));
  } else {
    snapshot = {
      ...current,
      seen: true,
    };
  }

  notify();
}