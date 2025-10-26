/**
 * Authentication Context for EDG-IA Dashboard
 * Manages authentication state, tokens, and user data
 */

"use client";

import React, { createContext, useContext, useReducer, useEffect, ReactNode } from 'react';
import { apiClient } from './api';
import { User, AuthState, LoginRequest, LoginResponse } from '@/types';

interface AuthContextType extends AuthState {
  login: (credentials: LoginRequest) => Promise<void>;
  logout: () => Promise<void>;
  refreshAuth: () => Promise<void>;
  updateUser: (user: User) => void;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

type AuthAction =
  | { type: 'SET_LOADING'; payload: boolean }
  | { type: 'SET_AUTH'; payload: { user: User; accessToken: string; refreshToken: string } }
  | { type: 'SET_USER'; payload: User }
  | { type: 'SET_MFA_REQUIRED'; payload: boolean }
  | { type: 'LOGOUT' };

const authReducer = (state: AuthState, action: AuthAction): AuthState => {
  switch (action.type) {
    case 'SET_LOADING':
      return { ...state, isLoading: action.payload };
    case 'SET_AUTH':
      return {
        ...state,
        user: action.payload.user,
        accessToken: action.payload.accessToken,
        refreshToken: action.payload.refreshToken,
        isAuthenticated: true,
        isLoading: false,
        requiresMFA: false,
      };
    case 'SET_USER':
      return { ...state, user: action.payload };
    case 'SET_MFA_REQUIRED':
      return { ...state, requiresMFA: action.payload };
    case 'LOGOUT':
      return {
        user: null,
        accessToken: null,
        refreshToken: null,
        isAuthenticated: false,
        isLoading: false,
        requiresMFA: false,
      };
    default:
      return state;
  }
};

const initialState: AuthState = {
  user: null,
  accessToken: null,
  refreshToken: null,
  isAuthenticated: false,
  isLoading: true,
  requiresMFA: false,
};

export const AuthProvider: React.FC<{ children: ReactNode }> = ({ children }) => {
  const [state, dispatch] = useReducer(authReducer, initialState);

  // Initialize auth state from localStorage
  useEffect(() => {
    const initAuth = async () => {
      const accessToken = localStorage.getItem('edg_access_token');
      const refreshToken = localStorage.getItem('edg_refresh_token');

      if (accessToken && refreshToken) {
        try {
          // Try to get current user info
          const response = await apiClient.getCurrentUser();
          if (response.data) {
            dispatch({
              type: 'SET_AUTH',
              payload: {
                user: response.data as User,
                accessToken,
                refreshToken,
              },
            });
          } else {
            // Token might be expired, try refresh
            await refreshAuth();
          }
        } catch (error) {
          console.error('Failed to initialize auth:', error);
          // Try refresh token
          await refreshAuth();
        }
      } else {
        dispatch({ type: 'SET_LOADING', payload: false });
      }
    };

    initAuth();
  }, []);

  const login = async (credentials: LoginRequest) => {
    dispatch({ type: 'SET_LOADING', payload: true });

    try {
      const response = await apiClient.login(credentials);

      if (response.data) {
        const loginData: LoginResponse = response.data as LoginResponse;

        if (loginData.requires_mfa) {
          dispatch({ type: 'SET_MFA_REQUIRED', payload: true });
          dispatch({ type: 'SET_LOADING', payload: false });
          return;
        }

        // Store tokens
        localStorage.setItem('edg_access_token', loginData.access_token);
        localStorage.setItem('edg_refresh_token', loginData.refresh_token);

        dispatch({
          type: 'SET_AUTH',
          payload: {
            user: loginData.user as User,
            accessToken: loginData.access_token,
            refreshToken: loginData.refresh_token,
          },
        });
      } else {
        throw new Error('Login failed');
      }
    } catch (error) {
      dispatch({ type: 'SET_LOADING', payload: false });
      throw error;
    }
  };

  const logout = async () => {
    try {
      await apiClient.logout();
    } catch (error) {
      console.error('Logout API call failed:', error);
    } finally {
      // Clear local storage and state regardless of API call success
      localStorage.removeItem('edg_access_token');
      localStorage.removeItem('edg_refresh_token');
      dispatch({ type: 'LOGOUT' });
    }
  };

  const refreshAuth = async () => {
    const refreshToken = localStorage.getItem('edg_refresh_token');
    if (!refreshToken) {
      dispatch({ type: 'LOGOUT' });
      return;
    }

    try {
      const response = await apiClient.refreshToken(refreshToken);
      if (response.data) {
        const newTokens = response.data as LoginResponse;
        localStorage.setItem('edg_access_token', newTokens.access_token);
        localStorage.setItem('edg_refresh_token', newTokens.refresh_token);

        // Get updated user info
        const userResponse = await apiClient.getCurrentUser();
        if (userResponse.data) {
          dispatch({
            type: 'SET_AUTH',
            payload: {
              user: userResponse.data as User,
              accessToken: newTokens.access_token,
              refreshToken: newTokens.refresh_token,
            },
          });
        }
      } else {
        throw new Error('Refresh failed');
      }
    } catch (error) {
      console.error('Token refresh failed:', error);
      localStorage.removeItem('edg_access_token');
      localStorage.removeItem('edg_refresh_token');
      dispatch({ type: 'LOGOUT' });
    }
  };

  const updateUser = (user: User) => {
    dispatch({ type: 'SET_USER', payload: user });
  };

  const value: AuthContextType = {
    ...state,
    login,
    logout,
    refreshAuth,
    updateUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};