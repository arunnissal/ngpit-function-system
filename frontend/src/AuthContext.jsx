import { useState } from 'react';
import api from './api';
import { jwtDecode } from "jwt-decode";
import { AuthContext } from './authContextObj';

function isTokenValid(token) {
  if (!token) return null;
  try {
    const decoded = jwtDecode(token);
    if (decoded.exp && decoded.exp * 1000 <= Date.now()) {
      return null;
    }
    return decoded;
  } catch {
    return null;
  }
}

function getInitialUser() {
  const accessToken = localStorage.getItem('access_token');
  const decodedAccess = isTokenValid(accessToken);
  if (decodedAccess) {
    return decodedAccess;
  }

  // If access token is missing or expired, check if a valid refresh token exists
  const refreshToken = localStorage.getItem('refresh_token');
  const decodedRefresh = isTokenValid(refreshToken);
  if (decodedRefresh && accessToken) {
    try {
      return jwtDecode(accessToken);
    } catch {
      return null;
    }
  }

  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
  return null;
}

export const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(getInitialUser);

  const login = async (email, password) => {
    const response = await api.post('auth/login/', { username: email, password });
    localStorage.setItem('access_token', response.data.access);
    if (response.data.refresh) {
      localStorage.setItem('refresh_token', response.data.refresh);
    }
    const decoded = jwtDecode(response.data.access);
    setUser(decoded);
    return decoded;
  };

  const logout = () => {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, login, logout, loading: false }}>
      {children}
    </AuthContext.Provider>
  );
};
