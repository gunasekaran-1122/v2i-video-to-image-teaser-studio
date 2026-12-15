import { createContext, useContext, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, hasTokens, setTokens } from "./api";
import { beginDemo, endDemo, getDemoUser, isDemo } from "./demo.js";

const Ctx = createContext(null);
export const useAuth = () => useContext(Ctx);

export function AuthProvider({ children }) {
  const navigate = useNavigate();
  const [demo, setDemo] = useState(() => isDemo());
  const [user, setUser] = useState(() => (isDemo() ? getDemoUser() : null));
  const [ready, setReady] = useState(() => (isDemo() ? true : !hasTokens()));

  useEffect(() => {
    let active = true;
    if (!isDemo() && hasTokens()) {
      api.me()
        .then((profile) => { if (active) setUser(profile); })
        .catch(() => { setTokens(null); if (active) setUser(null); })
        .finally(() => { if (active) setReady(true); });
    }
    const onLogout = () => setUser(null);
    window.addEventListener("v2i-logout", onLogout);
    return () => {
      active = false;
      window.removeEventListener("v2i-logout", onLogout);
    };
  }, []);

  const login = async (email, password, remember = true) => {
    const nextTokens = await api.login({ email, password });
    setTokens(nextTokens, remember);
    const profile = await api.me();
    setUser(profile);
    return profile;
  };

  // Registration creates an unverified account; the user enters the emailed
  // one-time code on the registration page before the API will issue a session.
  const register = (formData) => api.register(formData);

  const refreshUser = async () => {
    const profile = await api.me();
    setUser(profile);
    return profile;
  };

  // Opens a sandboxed, browser-only workspace with sample projects, videos and
  // teasers. No account is created and no request reaches the real API.
  const startDemo = () => {
    setTokens(null);
    beginDemo();
    setDemo(true);
    setUser(getDemoUser());
    setReady(true);
  };

  const logout = async () => {
    if (demo) {
      endDemo();
      setDemo(false);
      setUser(null);
      navigate("/", { replace: true });
      window.scrollTo({ top: 0 });
      return;
    }
    await api.logout();
    setTokens(null);
    setUser(null);
    navigate("/", { replace: true });
  };

  return (
    <Ctx.Provider value={{ user, ready, demo, login, register, refreshUser, startDemo, logout }}>
      {children}
    </Ctx.Provider>
  );
}
