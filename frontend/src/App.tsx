import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth";
import Health from "./Health";
import { Icon } from "./Icons";
import { EmptyState } from "./ui";
import { Login, ProfilePage, Register, VerifyEmail } from "./pages/Account";
import { ProductDetail, Products } from "./pages/Products";
import { ApplicationPage, LoanPage, MyLoans } from "./pages/Loans";
import { Payment } from "./pages/Payment";
import { History, TransactionPage } from "./pages/History";
import { Admin } from "./pages/Admin";
import type { Role } from "./types";

function Gate({ role }: { role?: Role }) {
  const { session } = useAuth();
  const location = useLocation();
  if (!session) return <Navigate to="/dang-nhap" replace state={{ next: location.pathname }} />;
  if (role && session.role !== role) return <Navigate to={session.role === "ADMIN" ? "/quan-tri" : "/khoan-vay"} replace />;
  return <Outlet />;
}

function Home() {
  const { session } = useAuth();
  if (session) return <Products />;
  return <>
    <section className="welcome-scene" aria-labelledby="welcome-title">
      <div className="welcome-copy">
        <p className="hero-label">QUẢN LÝ VAY TRẢ GÓP</p>
        <h1 id="welcome-title">Chào mừng đến <span>F168</span></h1>
        <p className="intro">Xem lịch trả góp, theo dõi dư nợ và quản lý các kỳ thanh toán trong cùng một tài khoản.</p>
        <div className="actions">
          <Link className="button primary" to="/dang-nhap">Đăng nhập <Icon name="arrow" /></Link>
          <Link className="button hero-secondary" to="/dang-ky">Đăng ký</Link>
        </div>
      </div>
      <img className="welcome-art" src="/illustrations/welcome.svg" width={600} height={416} alt="" />
    </section>
    <section className="guest-benefits" aria-label="Tính năng của F168">
      <article><span className="feature-icon"><Icon name="calendar" /></span><div><h2>Lịch trả góp dự kiến</h2>
        <p>Xem riêng tiền gốc, tiền lãi và tổng đến hạn của từng kỳ.</p></div></article>
      <article><span className="feature-icon"><Icon name="wallet" /></span><div><h2>Theo dõi khoản vay</h2>
        <p>Kiểm tra dư nợ gốc, trạng thái đơn và lịch sử giao dịch.</p></div></article>
      <article><span className="feature-icon"><Icon name="shield" /></span><div><h2>Xác minh bằng OTP</h2>
        <p>Dùng mã qua email để xác minh tài khoản và kỳ thanh toán.</p></div></article>
    </section>
    <section className="guest-process" aria-labelledby="process-title">
      <h2 id="process-title">Các bước sử dụng</h2>
      <ol><li>Đăng ký và xác minh email</li><li>Đăng nhập, xem lịch và nộp đơn</li><li>Theo dõi khoản vay và thanh toán mô phỏng</li></ol>
    </section>
  </>;
}

function MissingPage() {
  const { session } = useAuth();
  return <><h1 className="heading">Không tìm thấy trang</h1>
    <EmptyState icon="file" text="Đường dẫn này không có trong F168."
      action={<Link className="button primary" to="/">{session ? "Về danh sách gói vay" : "Về trang chào mừng"}</Link>} />
  </>;
}

function Brand() {
  return <Link to="/" className="brand">
    <span className="brand-mark"><Icon name="brand" /></span><span>F168 <small>Vay trả góp</small></span>
  </Link>;
}

function Layout() {
  const { session, logout } = useAuth();
  const location = useLocation();
  const [leaving, setLeaving] = useState(false);
  const [menuOpen, setMenuOpen] = useState(true);
  const admin = session?.role === "ADMIN";
  useEffect(() => {
    if (leaving && location.pathname === "/") setLeaving(false);
  }, [leaving, location.pathname]);

  return <div className={session ? "workspace" : "public-layout"}>
    <a className="skip-link" href="#content">Đến nội dung</a>
    {session ? <>
      <aside className={"workspace-sidebar" + (admin ? " admin-sidebar" : "")}>
        <div className="sidebar-head">
          <Brand />
          <button className="menu-toggle" type="button" aria-controls="workspace-navigation" aria-expanded={menuOpen}
            aria-label={menuOpen ? "Thu gọn điều hướng" : "Mở điều hướng"} onClick={() => setMenuOpen(value => !value)}>
            <Icon name={menuOpen ? "close" : "menu"} />
          </button>
        </div>
        <nav id="workspace-navigation" aria-label="Điều hướng chính" className={!menuOpen ? "mobile-collapsed" : undefined}>
          <NavLink to="/" end className={location.pathname.startsWith("/goi-vay/") ? "parent-current" : undefined}><Icon name="products" />Gói vay</NavLink>
          {!admin && <><NavLink to="/khoan-vay" className={location.pathname.startsWith("/don-vay/") ? "parent-current" : undefined}>
            <Icon name="wallet" />Khoản vay của tôi</NavLink><NavLink to="/giao-dich"><Icon name="history" />Lịch sử</NavLink></>}
          {admin && <NavLink to="/quan-tri"><Icon name="admin" />Quản trị</NavLink>}
        </nav>
      </aside>
      <header className="workspace-topbar">
        <span className="role-label"><Icon name={admin ? "admin" : "wallet"} />{admin ? "Quản trị viên" : "Không gian khách hàng"}</span>
        <div className="account">
          {!admin && <Link className="button secondary" to="/ho-so" aria-current={location.pathname === "/ho-so" ? "page" : undefined}>
            <Icon name="user" />Hồ sơ của tôi</Link>}
          <button className="quiet" onClick={() => { setLeaving(true); logout(); }}><Icon name="exit" />Đăng xuất</button>
        </div>
      </header>
    </> : <header className="topbar"><div className="topbar-inner">
      <Brand />
      {location.pathname !== "/" && location.pathname !== "/dang-nhap" && <Link to="/dang-nhap" className="button secondary">Đăng nhập</Link>}
    </div></header>}
    <main id="content" tabIndex={-1} className="shell" key={session?.userId || "guest"}>
      {leaving && location.pathname !== "/" ? <Navigate to="/" replace /> : <Outlet />}
    </main>
    <footer><div className="shell"><span>F168 · Đồ án Kiến trúc Hướng Dịch vụ</span>
      <Link to="/he-thong"><Icon name="server" />Trạng thái hệ thống &amp; Swagger</Link></div></footer>
  </div>;
}

export default function App() {
  return <Routes><Route element={<Layout />}>
    <Route index element={<Home />} />
    <Route path="/dang-nhap" element={<Login />} />
    <Route path="/dang-ky" element={<Register />} />
    <Route path="/xac-minh-email" element={<VerifyEmail />} />
    <Route path="/he-thong" element={<Health />} />
    <Route element={<Gate role="CUSTOMER" />}>
      <Route path="/ho-so" element={<ProfilePage />} />
      <Route path="/khoan-vay" element={<MyLoans />} />
      <Route path="/khoan-vay/thanh-toan/:id" element={<Payment />} />
      <Route path="/giao-dich" element={<History />} />
    </Route>
    <Route element={<Gate />}>
      <Route path="/goi-vay" element={<Navigate to="/" replace />} />
      <Route path="/goi-vay/:id" element={<ProductDetail />} />
      <Route path="/don-vay/:id" element={<ApplicationPage />} />
      <Route path="/khoan-vay/:id" element={<LoanPage />} />
      <Route path="/giao-dich/:id" element={<TransactionPage />} />
    </Route>
    <Route element={<Gate role="ADMIN" />}><Route path="/quan-tri" element={<Admin />} /></Route>
    <Route path="*" element={<MissingPage />} />
  </Route></Routes>;
}
