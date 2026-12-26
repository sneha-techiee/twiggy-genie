const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')).replace(/\/$/, '');
const TOKEN_KEY = 'twiggy.session';

export function getToken() {
  return sessionStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) sessionStorage.setItem(TOKEN_KEY, token);
  else sessionStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(status, detail) {
    super(messageFor(status, detail));
    this.status = status;
    this.detail = detail;
  }
}

function messageFor(status, detail) {
  const text = typeof detail === 'string' ? detail.toLowerCase() : '';
  if (status === 401) return 'Your session has expired. Please sign in again.';
  if (status === 403) return 'This action is not available for your account.';
  if (status === 404) return 'That item could not be found. Refresh and try again.';
  if (status === 409 && text.includes('cart changed')) return 'Your cart changed after the preview. Review it and create a new preview.';
  if (status === 409 && text.includes('confirmation')) return detail;
  if (status === 409 && text.includes('restaurant')) return detail;
  if (status === 409 && text.includes('email')) return 'An account with this email already exists. Try signing in instead.';
  if (status === 409) return 'The order changed before it could be completed. Please review and try again.';
  if (status === 410) return 'This order preview expired. Create a fresh preview to continue.';
  if (status === 422) return 'That request could not be completed with the current profile or cart. Please review your details.';
  if (status === 429) return 'There are too many requests right now. Wait a moment and try again.';
  if (status >= 500) return 'Twiggy Genie is having a moment. Please try again shortly.';
  return 'We could not complete that request. Please try again.';
}

export async function request(path, { method = 'GET', body, auth = true, signal } = {}) {
  const headers = new Headers({ Accept: 'application/json' });
  if (body !== undefined) headers.set('Content-Type', 'application/json');
  const token = getToken();
  if (auth && token) headers.set('Authorization', `Bearer ${token}`);
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new Error('Could not reach Twiggy Genie. Check that the backend is running and the API URL is correct.');
  }
  const payload = response.status === 204 ? null : await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && auth && token) {
      setToken(null);
      window.dispatchEvent(new Event('twiggy:unauthorized'));
    }
    throw new ApiError(response.status, payload?.detail ?? payload?.error);
  }
  return payload;
}

export const api = {
  signup: (body) => request('/api/auth/signup', { method: 'POST', body, auth: false }),
  login: (body) => request('/api/auth/login', { method: 'POST', body, auth: false }),
  logout: () => request('/api/auth/logout', { method: 'POST' }),
  profile: () => request('/api/profile'),
  updateProfile: (body) => request('/api/profile', { method: 'PATCH', body }),
  restaurants: (params = {}) => {
    const query = new URLSearchParams(Object.entries(params).filter(([, value]) => value !== undefined && value !== '' && value !== false));
    return request(`/api/restaurants${query.size ? `?${query}` : ''}`);
  },
  menu: (id) => request(`/api/restaurants/${encodeURIComponent(id)}/menu`),
  cart: () => request('/api/cart'),
  addItem: (body) => request('/api/cart/items', { method: 'POST', body }),
  updateItem: (dishId, body) => request(`/api/cart/items/${encodeURIComponent(dishId)}`, { method: 'PATCH', body }),
  removeItem: (dishId) => request(`/api/cart/items/${encodeURIComponent(dishId)}`, { method: 'DELETE' }),
  previewOrder: () => request('/api/orders/preview', { method: 'POST', body: {} }),
  confirmOrder: (body) => request('/api/orders/confirm', { method: 'POST', body }),
  placeOrder: (body) => request('/api/orders', { method: 'POST', body }),
  order: (id) => request(`/api/orders/${encodeURIComponent(id)}`),
  cancelOrder: (id) => request(`/api/orders/${encodeURIComponent(id)}/cancel`, { method: 'POST' }),
  chat: (body) => request('/api/chat', { method: 'POST', body }),
  createGroup: (body) => request('/api/group-orders', { method: 'POST', body }),
  group: (token) => request(`/api/group-orders/${encodeURIComponent(token)}`, { auth: false }),
  joinGroup: (body) => request('/api/group-orders/join', { method: 'POST', body, auth: false }),
  groupRestaurants: (token, cuisine = '') => request(`/api/group-orders/${encodeURIComponent(token)}/restaurants${cuisine ? `?cuisine=${encodeURIComponent(cuisine)}` : ''}`, { auth: false }),
  groupMenu: (token, id) => request(`/api/group-orders/${encodeURIComponent(token)}/restaurants/${encodeURIComponent(id)}/menu`, { auth: false }),
  groupAdd: (token, body) => request(`/api/group-orders/${encodeURIComponent(token)}/items`, { method: 'POST', body, auth: false }),
  closeGroup: (token) => request(`/api/group-orders/${encodeURIComponent(token)}/close`, { method: 'POST' }),
};
