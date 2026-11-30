import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError, api } from "../api";
import { useAuth } from "../auth";
import type { Profile } from "../types";
import { Heading, Notice, useAction, useCountdown, useResource } from "../ui";

type Challenge = { email: string; expires_at: string };
const mailFailed = (error: unknown) => error instanceof ApiError && error.code === "EMAIL_DELIVERY_FAILED";

export function Login() {
  const { login, session } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  if (session) return <Navigate to={session.role === "ADMIN" ? "/quan-tri" : "/khoan-vay"} replace />;
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void run(async () => {
      const role = await login(String(fields.get("email")), String(fields.get("password")));
      const next = location.state?.next;
      navigate(role === "ADMIN" ? "/quan-tri" : (typeof next === "string" && /^\/(?!\/)/.test(next) ? next : "/khoan-vay"), { replace: true });
    });
  }
  return <div className="form-page"><Heading title="Đăng nhập" detail="Quản lý khoản vay và các kỳ trả góp." />
    <form className="panel form-stack" onSubmit={submit}>
      <label>Email<input name="email" type="email" autoComplete="username" required /></label>
      <label>Mật khẩu<input name="password" type="password" autoComplete="current-password" required /></label>
      <Notice error={error} />
      <button className="primary" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
      <p className="actions"><Link to="/dang-ky">Đăng ký tài khoản</Link><Link to="/xac-minh-email">Xác minh email</Link></p>
    </form>
  </div>;
}

export function Register() {
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const email = String(values.get("email")).trim();
    void run(async () => {
      try {
        const challenge = await api<Challenge>("/auth/register", {
          method: "POST", body: { email, full_name: String(values.get("name")).trim(), password: values.get("password") },
        });
        navigate("/xac-minh-email", { replace: true, state: { email: challenge.email, expires: challenge.expires_at, sentAt: Date.now() } });
      } catch (cause) {
        if (!mailFailed(cause)) throw cause;
        navigate("/xac-minh-email", { replace: true, state: { email, sentAt: Date.now(), sendFailed: true } });
      }
    });
  }
  return <div className="form-page"><Heading title="Đăng ký" detail="Dùng email bạn có thể mở để nhận mã xác minh." />
    <form className="panel form-stack" onSubmit={submit}>
      <label>Họ và tên<input name="name" autoComplete="name" required maxLength={150} /></label>
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <label>Mật khẩu<input name="password" type="password" autoComplete="new-password" minLength={8} required /></label>
      <small>Mật khẩu có ít nhất 8 ký tự.</small>
      <Notice error={error} /><button className="primary" disabled={busy}>{busy ? "Đang gửi…" : "Đăng ký và gửi mã"}</button>
      <Link to="/dang-nhap">Đã có tài khoản? Đăng nhập</Link>
    </form>
  </div>;
}

export function VerifyEmail() {
  const { state } = useLocation();
  const navigate = useNavigate();
  const [email, setEmail] = useState<string>(state?.email ?? "");
  const [otp, setOtp] = useState("");
  const [expires, setExpires] = useState<number>(state?.expires ? Date.parse(state.expires) : 0);
  const [resendAt, setResendAt] = useState<number>(state?.sentAt ? state.sentAt + 60_000 : 0);
  const [sent, setSent] = useState<string>(state?.sendFailed ? "Tài khoản đã lưu. Hãy gửi lại mã sau khi hết thời gian chờ." : state?.expires ? "Đã gửi mã xác minh tới email." : "");
  const seconds = useCountdown(resendAt);
  const remaining = useCountdown(expires);
  const { busy, error, run, setError } = useAction();
  return <div className="form-page"><Heading title="Xác minh email" detail="Nhập mã gồm 6 chữ số trong email của bạn." />
    <form className="panel form-stack" onSubmit={event => {
      event.preventDefault();
      void run(async () => {
        await api("/auth/verify-email", { method: "POST", body: { email, otp, purpose: "EMAIL_VERIFICATION" } });
        navigate("/dang-nhap", { replace: true });
      });
    }}>
      <label>Email<input type="email" value={email} onChange={event => {
        setEmail(event.target.value); setOtp(""); setExpires(0); setResendAt(0); setSent(""); setError(null);
      }} required /></label>
      <label>Mã xác minh<input inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6}
        value={otp} onChange={event => setOtp(event.target.value)} required /></label>
      {sent && <p role="status" className="notice">{sent}</p>}
      {expires > 0 && <small>{remaining ? `Mã còn hiệu lực khoảng ${remaining} giây.` : "Mã đã hết thời gian hiển thị. Bạn có thể xin mã mới."}</small>}
      <Notice error={error} />
      <div className="actions">
        <button className="primary" disabled={busy}>Xác minh</button>
        <button type="button" disabled={busy || seconds > 0} onClick={() => {
          void run(async () => {
            if (!email.trim()) throw new Error("Nhập email để gửi lại mã.");
            try {
              const challenge = await api<Challenge>("/auth/resend-verification", { method: "POST", body: { email: email.trim() } });
              setExpires(Date.parse(challenge.expires_at)); setSent("Đã gửi mã mới."); setOtp("");
              setResendAt(Date.now() + 60_000);
            } catch (cause) {
              if (mailFailed(cause)) { setResendAt(Date.now() + 60_000); setExpires(0); setSent(""); setOtp(""); }
              throw cause;
            }
          });
        }}>{seconds ? `Gửi lại sau ${seconds}s` : "Gửi lại mã"}</button>
      </div>
    </form>
  </div>;
}

export function ProfilePage() {
  const { session } = useAuth();
  const { data, loading, error } = useResource<Profile>("/users/me", session?.token);
  return <div className="form-page"><Heading title="Hồ sơ của tôi" action={<Link to="/khoan-vay">Về khoản vay</Link>} />
    {loading && <p role="status">Đang tải hồ sơ…</p>}<Notice error={error} />
    {data && <ProfileForm initial={data} token={session!.token} />}
  </div>;
}

function ProfileForm({ initial, token }: { initial: Profile; token: string }) {
  const [profile, setProfile] = useState(initial);
  const [saved, setSaved] = useState(false);
  const { busy, error, run } = useAction();
  return <form className="form-stack panel" onSubmit={event => {
    event.preventDefault();
    setSaved(false);
    void run(async () => {
      const updated = await api<Profile>("/users/me", { token, method: "PATCH",
        body: { full_name: profile.full_name.trim(), phone: profile.phone?.trim() || null } });
      setProfile(updated); setSaved(true);
    });
  }}>
    <label>Email<input value={profile.email} readOnly /></label>
    <label>Họ và tên<input value={profile.full_name} required maxLength={150}
      onChange={event => { setSaved(false); setProfile({ ...profile, full_name: event.target.value }); }} /></label>
    <label>Số điện thoại<input type="tel" value={profile.phone ?? ""} maxLength={20}
      onChange={event => { setSaved(false); setProfile({ ...profile, phone: event.target.value }); }} /></label>
    {saved && <p className="notice success" role="status">Đã lưu hồ sơ.</p>}<Notice error={error} />
    <button className="primary" disabled={busy}>Lưu hồ sơ</button>
  </form>;
}
