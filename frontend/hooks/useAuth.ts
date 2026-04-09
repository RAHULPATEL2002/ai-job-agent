/**
 * Authentication hook with memoized actions.
 */

import { useCallback, useEffect, useMemo } from "react";

import { authApi } from "@/lib/api";
import { logger } from "@/lib/logger";
import { useAuthStore } from "@/store/useAuthStore";
import { getErrorMessage } from "@/lib/utils";

export function useAuth() {
  const {
    user,
    token,
    isLoading,
    error,
    isHydrated,
    login,
    logout,
    setError,
    setIsLoading,
  } = useAuthStore();

  const getProfile = useCallback(async () => {
    if (!token) return null;
    try {
      const response = await authApi.getProfile();
      useAuthStore.getState().setUser(response.data);
      return response.data;
    } catch (caughtError) {
      logger.warn("Failed to fetch profile", caughtError);
      useAuthStore.getState().logout();
      return null;
    }
  }, [token]);

  useEffect(() => {
    if (!isHydrated || !token || user) return;
    void getProfile();
  }, [getProfile, isHydrated, token, user]);

  const register = useCallback(
    async (name: string, email: string, password: string) => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await authApi.register(name, email, password);
        const { access_token, refresh_token, user: userData } = response.data;
        login(access_token, refresh_token, userData);
        return userData;
      } catch (caughtError) {
        setError(getErrorMessage(caughtError));
        throw caughtError;
      } finally {
        setIsLoading(false);
      }
    },
    [login, setError, setIsLoading]
  );

  const loginUser = useCallback(
    async (email: string, password: string) => {
      setIsLoading(true);
      setError(null);
      try {
        const response = await authApi.login(email, password);
        const { access_token, refresh_token, user: userData } = response.data;
        login(access_token, refresh_token, userData);
        return userData;
      } catch (caughtError) {
        setError(getErrorMessage(caughtError));
        throw caughtError;
      } finally {
        setIsLoading(false);
      }
    },
    [login, setError, setIsLoading]
  );

  const updateProfile = useCallback(
    async (data: { name?: string; email?: string }) => {
      setError(null);
      try {
        const response = await authApi.updateProfile(data);
        useAuthStore.getState().setUser(response.data);
        return response.data;
      } catch (caughtError) {
        setError(getErrorMessage(caughtError));
        throw caughtError;
      }
    },
    [setError]
  );

  return useMemo(
    () => ({
      user,
      token,
      isLoading,
      error,
      isHydrated,
      isAuthenticated: Boolean(token),
      register,
      login: loginUser,
      getProfile,
      updateProfile,
      logout,
    }),
    [
      error,
      getProfile,
      isHydrated,
      isLoading,
      loginUser,
      logout,
      register,
      token,
      updateProfile,
      user,
    ]
  );
}
