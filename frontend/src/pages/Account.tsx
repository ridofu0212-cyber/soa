import { useState, type FormEvent } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { ApiError, api } from "../api";
import { useAuth } from "../auth";
import { PasswordField } from "../formFields";
import type { Profile } from "../types";
import { Icon } from "../Icons";
import { Heading, Loading, Notice, useAction, useCountdown, useResource } from "../ui";

type Challenge = { email: string; expires_at: string };
const mailFailed = (error: unknown) => error instanceof ApiError && error.code === "EMAIL_DELIVERY_FAILED";

export function Login() {
  const { login, session } = useAuth();
  const location = useLocation();
  const { busy, error, run } = useAction();
  if (session) {
    const next = location.state?.next;
    const path = typeof next === "string" && /^\/(?![\/\\])/.test(next) ? next : "";
    const productLink = /^\/goi-vay(?:\/[^/]+)?$/.test(path);
    const target = productLink ? path : session.role === "ADMIN" ? "/quan-tri" : path || "/khoan-vay";
    return <Navigate to={target} replace />;
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void run(async () => { await login(String(fields.get("email")), String(fields.get("password"))); });
  }
  return <div className="login-scene">
    <section className="login-fields" aria-labelledby="login-title">
      <span className="feature-icon auth-icon"><Icon name="user" /></span>
      <h1 id="login-title">Đăng nhập</h1>
      <p className="intro">Quản lý khoản vay và các kỳ trả góp của bạn.</p>
      <form className="form-stack" onSubmit={submit}>
        <label>Email<input name="email" type="email" autoComplete="username" required /></label>
        <PasswordField autoComplete="current-password" />
        <Notice error={error} />
        <button className="primary" disabled={busy}>{busy ? "Đang đăng nhập…" : "Đăng nhập"}</button>
        <p className="actions"><Link to="/dang-ky">Đăng ký tài khoản</Link><Link to="/xac-minh-email">Xác minh email</Link></p>
      </form>
    </section>
    <aside className="login-visual">
      <img src="/illustrations/login.svg" width={520} height={360} alt="" />
      <h2>Theo dõi từng kỳ trả góp</h2>
      <p>Xem lịch trả góp, xác nhận thanh toán qua email và tra cứu giao dịch.</p>
    </aside>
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
  return <div className="login-scene auth-flow">
    <section className="login-fields">
      <span className="feature-icon auth-icon"><Icon name="user" /></span>
      <Heading title="Đăng ký" detail="Dùng email bạn có thể mở để nhận mã xác minh." />
      <form className="form-stack" onSubmit={submit}>
      <label>Họ và tên<input name="name" autoComplete="name" required maxLength={150} /></label>
      <label>Email<input name="email" type="email" autoComplete="email" required /></label>
      <PasswordField autoComplete="new-password" minLength={8} />
      <small>Mật khẩu có ít nhất 8 ký tự.</small>
      <Notice error={error} /><button className="primary" disabled={busy}>{busy ? "Đang gửi…" : "Đăng ký và gửi mã"}</button>
        <Link to="/dang-nhap">Đã có tài khoản? Đăng nhập</Link>
      </form>
    </section>
    <AuthAside verify={false} />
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
  return <div className="login-scene auth-flow">
    <section className="login-fields">
      <span className="feature-icon auth-icon"><Icon name="mail" /></span>
      <Heading title="Xác minh email" detail="Nhập mã gồm 6 chữ số trong email của bạn." />
      <form className="form-stack" onSubmit={event => {
      event.preventDefault();
      void run(async () => {
        await api("/auth/verify-email", { method: "POST", body: { email, otp, purpose: "EMAIL_VERIFICATION" } });
        navigate("/dang-nhap", { replace: true });
      });
    }}>
      <label>Email<input type="email" value={email} onChange={event => {
        setEmail(event.target.value); setOtp(""); setExpires(0); setResendAt(0); setSent(""); setError(null);
      }} required /></label>
      <label>Mã xác minh<input className="otp-input" inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{6}" maxLength={6}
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
    </section>
    <AuthAside verify />
  </div>;
}

function AuthAside({ verify }: { verify: boolean }) {
  return <aside className="login-visual">
    <img src="/illustrations/login.svg" width={520} height={360} alt="" />
    <h2>{verify ? "Kiểm tra hộp thư của bạn" : "Bắt đầu với tài khoản F168"}</h2>
    <p>{verify ? "Nếu chưa thấy mã, hãy kiểm tra thư rác trước khi yêu cầu gửi lại."
      : "Sau khi xác minh email, bạn có thể đăng nhập và xem lịch trả góp dự kiến."}</p>
  </aside>;
}

export function ProfilePage() {
  const { session } = useAuth();
  const { data, loading, error } = useResource<Profile>("/users/me", session?.token);
  return <div className="profile-page">
    <Heading title="Hồ sơ của tôi" detail="Cập nhật thông tin liên hệ và thông tin cá nhân." action={<Link className="button" to="/khoan-vay">Về khoản vay</Link>} />
    {loading && <Loading text="Đang tải hồ sơ…" />}<Notice error={error} />
    {data && session && <ProfileForm initial={data} token={session.token} />}
  </div>;
}

function ProfileForm({ initial, token }: { initial: Profile; token: string }) {
  const [profile, setProfile] = useState(initial);
  const [draft, setDraft] = useState(initial);
  const [saved, setSaved] = useState(false);
  const { busy, error, run, setError } = useAction();
  const initials = profile.full_name.trim().split(/\s+/).slice(-2).map(word => Array.from(word)[0]).join("").toUpperCase();
  // Ngày giới hạn theo lịch Việt Nam. Giữ chuỗi YYYY-MM-DD, không chuyển ngày sinh qua UTC.
  const localDate = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Asia/Ho_Chi_Minh", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts();
  const dateParts = Object.fromEntries(localDate.map(({ type, value }) => [type, value]));
  const today = `${dateParts.year}-${dateParts.month}-${dateParts.day}`;

  type Editable = Pick<Profile, "full_name" | "phone" | "date_of_birth" | "address">;
  function change(field: keyof Editable, value: string) {
    setDraft(current => ({ ...current, [field]: value }));
    setSaved(false);
    setError(null);
  }

  return <section className="panel profile-card" aria-labelledby="profile-name">
    <div className="profile-identity">
      <div className="profile-avatar" aria-hidden="true">{initials}</div>
      <div><h2 id="profile-name">{profile.full_name}</h2><p><Icon name="shield" /> Email đã xác minh</p></div>
    </div>
    <form className="form-stack" onSubmit={event => {
      event.preventDefault();
      const values: Editable = {
        full_name: draft.full_name.trim(),
        phone: draft.phone?.trim() || null,
        date_of_birth: draft.date_of_birth || null,
        address: draft.address?.trim() || null,
      };
      // Chỉ gửi trường đã đổi. Ô tùy chọn bị xóa gửi null, trường bỏ qua giữ nguyên.
      const body: Partial<Editable> = {};
      if (values.full_name !== profile.full_name) body.full_name = values.full_name;
      if (values.phone !== profile.phone) body.phone = values.phone;
      if (values.date_of_birth !== profile.date_of_birth) body.date_of_birth = values.date_of_birth;
      if (values.address !== profile.address) body.address = values.address;
      setSaved(false);
      void run(async () => {
        const updated = await api<Profile>("/users/me", { token, method: "PATCH", body });
        setProfile(updated);
        setDraft(updated);
        setSaved(true);
      });
    }}>
      <fieldset className="profile-fields" disabled={busy}>
        <legend>Thông tin cá nhân</legend>
        <p id="profile-optional">Bạn có thể bỏ trống số điện thoại, ngày sinh và địa chỉ.</p>
        <label>Họ và tên<input name="full_name" value={draft.full_name} onChange={event => change("full_name", event.target.value)} autoComplete="name" required maxLength={150} /></label>
        <label>Email<input type="email" value={profile.email} readOnly /></label>
        <label>Số điện thoại<input name="phone" type="tel" value={draft.phone ?? ""} onChange={event => change("phone", event.target.value)} autoComplete="tel" maxLength={20} /></label>
        <label>Ngày sinh<input name="date_of_birth" type="date" max={today} value={draft.date_of_birth ?? ""}
          onChange={event => change("date_of_birth", event.target.value)}
          aria-describedby="profile-optional" autoComplete="bday" /></label>
        <label className="profile-address">Địa chỉ<input name="address" value={draft.address ?? ""}
          onChange={event => change("address", event.target.value)}
          autoComplete="street-address" maxLength={255} /></label>
      </fieldset>
      {saved && <p className="notice success" role="status">Đã lưu hồ sơ.</p>}
      <Notice error={error} />
      <button className="primary" disabled={busy}>{busy ? "Đang lưu…" : "Lưu hồ sơ"}</button>
    </form>
  </section>;
}
