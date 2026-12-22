import axios from 'axios';

let rawURL = (import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1/').trim();

// Ensure trailing slash and /api/v1/ suffix if only the backend origin was provided
if (rawURL) {
  const withoutTrailing = rawURL.replace(/\/+$/, '');
  rawURL = withoutTrailing.endsWith('/api/v1')
    ? `${withoutTrailing}/`
    : `${withoutTrailing}/api/v1/`;
}

// Auto-upgrade to HTTPS for production remote hosts if page is HTTPS
if (window.location.protocol === 'https:' && rawURL.startsWith('http://') && !rawURL.includes('localhost') && !rawURL.includes('127.0.0.1')) {
  rawURL = rawURL.replace('http://', 'https://');
}

export const baseURL = rawURL;

const api = axios.create({
  baseURL: baseURL,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
}, (error) => {
  return Promise.reject(error);
});

let refreshPromise = null;

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const statusCode = error.response?.status;
    const url = originalRequest?.url || '';

    if (
      statusCode === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !url.includes('auth/login/') &&
      !url.includes('auth/refresh/')
    ) {
      const refreshToken = localStorage.getItem('refresh_token');
      if (!refreshToken) {
        localStorage.removeItem('access_token');
        if (window.location.pathname !== '/login') {
          window.location.href = '/login';
        }
        return Promise.reject(error);
      }

      originalRequest._retry = true;
      try {
        if (!refreshPromise) {
          refreshPromise = axios
            .post(`${baseURL}auth/refresh/`, { refresh: refreshToken })
            .then((res) => {
              const newAccess = res.data.access;
              localStorage.setItem('access_token', newAccess);
              if (res.data.refresh) {
                localStorage.setItem('refresh_token', res.data.refresh);
              }
              return newAccess;
            })
            .finally(() => {
              refreshPromise = null;
            });
        }
        const newAccess = await refreshPromise;
        originalRequest.headers.Authorization = `Bearer ${newAccess}`;
        return api(originalRequest);
      } catch (refreshErr) {
        localStorage.removeItem('access_token');
        localStorage.removeItem('refresh_token');
        if (window.location.pathname !== '/login') {
          window.location.href = '/login';
        }
        return Promise.reject(refreshErr);
      }
    }

    return Promise.reject(error);
  }
);

export default api;
