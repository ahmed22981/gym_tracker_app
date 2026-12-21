import {
  createContext,
  useContext,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import {
  completeOnboardingState,
  getSnapshot,
  login,
  logout,
  subscribe,
} from "../services/authSession";

interface AuthContextType {
  token: string | null;
  userName: string | null;
  hasSeenOnboarding: boolean;
  login: (accessToken: string, refreshToken?: string) => void;
  logout: () => void;
  completeOnboardingState: () => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({children}: {children: ReactNode}) {
  const {token, name, seen, session} = useSyncExternalStore(
    subscribe,
    getSnapshot,
  );

  return (
    <AuthContext.Provider
      key={session}
      value={{
        token,
        userName: name,
        hasSeenOnboarding: seen,
        login,
        logout,
        completeOnboardingState,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export const useAuth = () => {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }

  return context;
};
