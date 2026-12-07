import api from '../api';
import { unwrapList } from './pagination';

const cacheStore = new Map();
const CACHE_TTL_MS = 60 * 1000;

export async function fetchCachedList(key, endpoint, params = { page_size: 100 }) {
  const existing = cacheStore.get(key);
  if (existing && Date.now() - existing.ts < CACHE_TTL_MS) {
    return existing.data;
  }
  const response = await api.get(endpoint, { params });
  const data = unwrapList(response.data);
  cacheStore.set(key, { data, ts: Date.now() });
  return data;
}

export function invalidateCache(key) {
  if (key) {
    cacheStore.delete(key);
  } else {
    cacheStore.clear();
  }
}
