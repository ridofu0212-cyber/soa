import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Role } from "./types";

const STORAGE = "f168.access";
type Session = { token: string; userId: string; role: Role; expiresAt: number };
type Auth = {
  session: Session | null; login: (email: string, password: string) => Promise<void>; logout: () => void;
  applicationRevision: number; applicationSaved: (userId: string) => void;
};
const Context = createContext<Auth | null>(null);

// Claim chỉ điều hướng UI. API của từng service vẫn kiểm chữ ký và quyền thật.
function readSession(token: string | null): Session | null {
  if (!token) return null;
  try {
    const claims = JSON.parse(atob(token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")));
    if ((claims.role !== "CUSTOMER" && claims.role !== "ADMIN") || typeof claims.sub !== "string"
        || typeof claims.exp !== "number" || claims.exp * 1000 <= Date.now()) return null;
    return { token, role: claims.role, userId: claims.sub, expiresAt: claims.exp * 1000 };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState(() => readSession(sessionStorage.getItem(STORAGE)));
  const [revisions, setRevisions] = useState<Record<string, number>>({});
  // POST có thể hoàn tất sau khi người dùng đã mở trang khoản vay. Đánh dấu đúng user.
  function applicationSaved(userId: string) {
    setRevisions(previous => ({ ...previous, [userId]: (previous[userId] ?? 0) + 1 }));
  }
  const applicationRevision = session ? revisions[session.userId] ?? 0 : 0;

  function logout() {
    sessionStorage.removeItem(STORAGE);
    setSession(null);
  }
  useEffect(() => {
    if (!session) {
      sessionStorage.removeItem(STORAGE);
      return;
    }
    const onUnauthorized = (event: Event) => {
      if ((event as CustomEvent<string>).detail === session.token) logout();
    };
    const timer = window.setTimeout(logout, Math.max(0, session.expiresAt - Date.now()));
    window.addEventListener("f168:unauthorized", onUnauthorized);
    return () => {
      window.removeEventListener("f168:unauthorized", onUnauthorized);
      window.clearTimeout(timer);
    };
  }, [session]);

  async function login(email: string, password: string) {
    const data = await api<{ access_token: string }>("/auth/login", {
      method: "POST", body: new URLSearchParams({ username: email, password }),
    });
    const next = readSession(data.access_token);
    if (!next) throw new Error("Phiên đăng nhập trả về không hợp lệ.");
    sessionStorage.setItem(STORAGE, next.token);
    setSession(next);
  }
  return <Context.Provider value={{ session, login, logout, applicationRevision, applicationSaved }}>{children}</Context.Provider>;
}

export function useAuth() {
  const auth = useContext(Context);
  if (!auth) throw new Error("Thiếu AuthProvider");
  return auth;
}
