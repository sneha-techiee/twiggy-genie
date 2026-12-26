import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, getToken, setToken } from '../api/client.js';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setSession] = useState(getToken);
  const [profile, setProfile] = useState(null);
  const [ready, setReady] = useState(!getToken());

  const refreshProfile = useCallback(async () => {
    const fresh = await api.profile();
    setProfile(fresh);
    return fresh;
  }, []);

  useEffect(() => {
    const expired = () => { setSession(null); setProfile(null); };
    window.addEventListener('twiggy:unauthorized', expired);
    return () => window.removeEventListener('twiggy:unauthorized', expired);
  }, []);

  useEffect(() => {
    if (!token) { setProfile(null); setReady(true); return; }
    let live = true;
    api.profile().then((fresh) => { if (live) setProfile(fresh); }).catch(() => {
      if (live) { setToken(null); setSession(null); setProfile(null); }
    }).finally(() => { if (live) setReady(true); });
    return () => { live = false; };
  }, [token]);

  const signIn = async (email, password) => {
    const result = await api.login({ email, password });
    setToken(result.token);
    setSession(result.token);
    const fresh = await api.profile();
    setProfile(fresh);
    return fresh;
  };

  const signUp = async (body) => {
    await api.signup(body);
    return signIn(body.email, body.password);
  };

  const signOut = async () => {
    try { if (token) await api.logout(); } catch { /* Clear the local session even when the backend cannot be reached. */ } finally {
      setToken(null); setSession(null); setProfile(null);
    }
  };

  const value = useMemo(() => ({ token, profile, ready, signIn, signUp, signOut, refreshProfile, setProfile }), [token, profile, ready, refreshProfile]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider');
  return value;
}
