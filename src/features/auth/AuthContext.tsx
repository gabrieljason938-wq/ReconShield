import * as React from 'react';
import type { User, LoginParams } from '@/types';
import { api, IS_MOCK_MODE, clearTokens, setToken as setClientToken, getToken as getClientToken } from '@/api';
import { MOCK_USER } from '@/api/mock/data';
import { showGlobalToast } from '@/context/ToastContext';

interface AuthContextType {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (credentials: LoginParams | string, remember?: boolean) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<User | null>;
}

const AuthContext = React.createContext<AuthContextType>({
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: true,
  login: async () => MOCK_USER,
  logout: async () => {},
  refreshUser: async () => null,
});

const TOKEN_KEY = 'rs_token';
const AUTH_USER_KEY = 'reconshield_auth_user';
const REMEMBER_KEY = 'reconshield_remember';

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setTokenState] = React.useState<string | null>(() => getClientToken());
  const [user, setUser] = React.useState<User | null>(() => {
    // In mock mode, initialize with mock user if no stored user
    if (IS_MOCK_MODE) {
      try {
        const sessionUser = sessionStorage.getItem(AUTH_USER_KEY);
        if (sessionUser) return JSON.parse(sessionUser);
        const remembered = localStorage.getItem(REMEMBER_KEY);
        const localUser = localStorage.getItem(AUTH_USER_KEY);
        if (remembered === 'true' && localUser) return JSON.parse(localUser);
      } catch {
        // storage error
      }
      return MOCK_USER;
    }
    return null;
  });

  const [isLoading, setIsLoading] = React.useState<boolean>(!IS_MOCK_MODE);

  const persistSession = React.useCallback((sessionUser: User, sessionToken: string, remember = true) => {
    setTokenState(sessionToken);
    setClientToken(sessionToken);
    setUser(sessionUser);
    try {
      sessionStorage.setItem(TOKEN_KEY, sessionToken);
      sessionStorage.setItem(AUTH_USER_KEY, JSON.stringify(sessionUser));
      if (remember) {
        localStorage.setItem(REMEMBER_KEY, 'true');
        localStorage.setItem(AUTH_USER_KEY, JSON.stringify(sessionUser));
      } else {
        localStorage.removeItem(REMEMBER_KEY);
        localStorage.removeItem(AUTH_USER_KEY);
      }
    } catch (err) {
      console.warn('[AuthProvider] storage quota or access error', err);
    }
  }, []);

  const clearSession = React.useCallback(() => {
    setTokenState(null);
    clearTokens();
    setUser(null);
    try {
      sessionStorage.removeItem(TOKEN_KEY);
      sessionStorage.removeItem(AUTH_USER_KEY);
      localStorage.removeItem(REMEMBER_KEY);
      localStorage.removeItem(AUTH_USER_KEY);
    } catch (err) {
      console.warn('[AuthProvider] storage clear error', err);
    }
  }, []);

  // On mount: Verify session via GET /api/auth/me against running backend
  const refreshUser = React.useCallback(async (): Promise<User | null> => {
    if (IS_MOCK_MODE) {
      setIsLoading(false);
      return user || MOCK_USER;
    }

    try {
      const res = await api.auth.me();
      if (res && res.data) {
        setUser(res.data);
        return res.data;
      }
      return null;
    } catch {
      setUser(null);
      clearTokens();
      return null;
    } finally {
      setIsLoading(false);
    }
  }, [user]);

  React.useEffect(() => {
    let isMounted = true;

    async function loadActiveSession() {
      if (IS_MOCK_MODE) {
        if (isMounted) setIsLoading(false);
        return;
      }

      try {
        const res = await api.auth.me();
        if (isMounted && res && res.data) {
          setUser(res.data);
        }
      } catch {
        if (isMounted) {
          setUser(null);
          clearTokens();
        }
      } finally {
        if (isMounted) {
          setIsLoading(false);
        }
      }
    }

    loadActiveSession();

    return () => {
      isMounted = false;
    };
  }, []);

  const login = React.useCallback(
    async (credentials: LoginParams | string, remember = true): Promise<User> => {
      setIsLoading(true);
      try {
        const payload: LoginParams =
          typeof credentials === 'string'
            ? { email: credentials, password: 'assessment-key-2026' }
            : credentials;

        const res = await api.auth.login(payload);
        const authenticatedUser = res.data.user;
        const authToken = res.data.token;

        persistSession(authenticatedUser, authToken, remember);
        return authenticatedUser;
      } finally {
        setIsLoading(false);
      }
    },
    [persistSession],
  );

  const logout = React.useCallback(async () => {
    setIsLoading(true);
    try {
      await api.auth.logout();
    } catch {
      // Proceed even if network request fails
    } finally {
      clearSession();
      setIsLoading(false);
    }
  }, [clearSession]);

  // Global Event Listeners: 401 Unauthorized, 403 Forbidden, and Network Failures
  React.useEffect(() => {
    const handleUnauthorized = (e: Event) => {
      const customEvent = e as CustomEvent<{ message?: string }>;
      clearSession();
      showGlobalToast(
        customEvent.detail?.message || 'Your session has expired. Please sign in again.',
        'error',
        'Session Expired',
      );
      if (typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
        window.location.assign('/login');
      }
    };

    const handleForbidden = (e: Event) => {
      const customEvent = e as CustomEvent<{ message?: string }>;
      showGlobalToast(
        customEvent.detail?.message || 'You do not have permission to perform this action.',
        'error',
        'Access Denied (403)',
      );
    };

    window.addEventListener('auth:unauthorized', handleUnauthorized);
    window.addEventListener('auth:forbidden', handleForbidden);

    return () => {
      window.removeEventListener('auth:unauthorized', handleUnauthorized);
      window.removeEventListener('auth:forbidden', handleForbidden);
    };
  }, [clearSession]);

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isAuthenticated: !!user,
        isLoading,
        login,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return React.useContext(AuthContext);
}
