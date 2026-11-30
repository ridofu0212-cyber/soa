import { Link, Navigate, NavLink, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "./auth";
import Health from "./Health";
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

function Layout() {
  const { session, logout } = useAuth();
  const navigate = useNavigate();
  return <>
    <a className="skip-link" href="#content">Đến nội dung</a>
    <header className="topbar"><div className="topbar-inner">
      <Link to="/" className="brand"><span className="brand-mark" aria-hidden="true">F</span>
        <span>F168 <small>Vay trả góp</small></span>
      </Link>
      <nav aria-label="Điều hướng chính">
        <NavLink to="/" end>Gói vay</NavLink>
        {session?.role === "CUSTOMER" && <><NavLink to="/khoan-vay">Khoản vay của tôi</NavLink><NavLink to="/giao-dich">Lịch sử</NavLink></>}
        {session?.role === "ADMIN" && <NavLink to="/quan-tri">Quản trị</NavLink>}
      </nav>
      <div className="account">
        {session?.role === "CUSTOMER" && <details className="profile-menu">
          <summary>Tài khoản <span aria-hidden="true">▾</span></summary>
          <Link to="/ho-so" onClick={event => { event.currentTarget.closest("details")!.open = false; }}>Hồ sơ của tôi</Link>
        </details>}
        {session?.role === "ADMIN" && <span className="role-label">Quản trị viên</span>}
        {session ? <button className="quiet" onClick={() => { logout(); navigate("/"); }}>Đăng xuất</button>
          : <Link to="/dang-nhap" className="button primary">Đăng nhập</Link>}
      </div>
    </div></header>
    <main id="content" className="shell" key={session?.userId || "guest"}><Outlet /></main>
    <footer><div className="shell"><span>F168 · Đồ án Kiến trúc Hướng Dịch vụ</span>
      <Link to="/he-thong">Trạng thái hệ thống &amp; Swagger</Link></div></footer>
  </>;
}

export default function App() {
  return <Routes><Route element={<Layout />}>
    <Route index element={<Products />} />
    <Route path="/goi-vay/:id" element={<ProductDetail />} />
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
      <Route path="/don-vay/:id" element={<ApplicationPage />} />
      <Route path="/khoan-vay/:id" element={<LoanPage />} />
      <Route path="/giao-dich/:id" element={<TransactionPage />} />
    </Route>
    <Route element={<Gate role="ADMIN" />}><Route path="/quan-tri" element={<Admin />} /></Route>
    <Route path="*" element={<><h1>Không tìm thấy trang</h1><Link to="/">Về danh sách gói vay</Link></>} />
  </Route></Routes>;
}
