import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import type { ApplicationDetail, Page, Preview, Product, ScheduleRow } from "../types";
import { day, Heading, money, Notice, Pager, rate, Status, Table, useAction, useResource } from "../ui";

export function Products() {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const result = useResource<Page<Product>>(`/loan-products?limit=12&offset=${offset}`, undefined, revision);
  return <>
    <div className="hero">
      <div className="hero-lines" aria-hidden="true" />
      <div className="hero-body">
        <h1>Chọn gói vay trả góp</h1>
        <p>So sánh hạn mức và kỳ hạn. Xem số tiền gốc, lãi và ngày đến hạn của từng kỳ trước khi nộp đơn.</p>
        <a href="#danh-sach" className="button hero-button">Xem các gói vay <span aria-hidden="true">↓</span></a>
      </div>
    </div>
    <section id="danh-sach" className="section-space" aria-labelledby="product-heading">
      <div className="section-heading">
        <div><h2 id="product-heading">Các gói vay đang mở</h2><p>Chọn gói để xem điều kiện và lịch dự kiến.</p></div>
        {session?.role === "CUSTOMER" && <Link to="/khoan-vay" className="button">Khoản vay của tôi</Link>}
      </div>
      {result.loading && <p className="panel" role="status">Đang tải gói vay…</p>}
      <Notice error={result.error} />
      {Boolean(result.error) && <button onClick={() => reload(revision + 1)}>Tải lại</button>}
      {result.data?.items.length === 0 && <p className="panel">Hiện chưa có gói vay nào đang mở.</p>}
      <div className="product-grid">{result.data?.items.map(product => <article className="product-card" key={product.id}>
        <span className="product-icon" aria-hidden="true">₫</span><h3>{product.name}</h3>
        <dl><div><dt>Hạn mức</dt><dd>{money(product.min_amount)} – {money(product.max_amount)}</dd></div>
          <div><dt>Lãi suất năm</dt><dd>{rate(product.annual_interest_rate)}</dd></div>
          <div><dt>Kỳ hạn</dt><dd>{product.allowed_terms_months.join(" / ")} tháng</dd></div></dl>
        <Link to={`/goi-vay/${product.id}`} className="button secondary" aria-label={`Xem gói ${product.name}`}>Xem gói vay <span aria-hidden="true">→</span></Link>
      </article>)}</div>
      {result.data && <Pager {...result.data} change={setOffset} />}
    </section>
  </>;
}

export function Schedule({ rows }: { rows: ScheduleRow[] }) {
  return <Table columns={["Kỳ", "Đến hạn", "Gốc đầu kỳ", "Tiền gốc", "Tiền lãi", "Tổng đến hạn"]}>
    {rows.map(row => <tr key={row.installment_number}><td>{row.installment_number}</td><td>{day(row.due_date)}</td>
      <td>{money(row.opening_principal)}</td><td>{money(row.principal_due)}</td><td>{money(row.interest_due)}</td><td>{money(row.total_due)}</td></tr>)}
  </Table>;
}

export function ProductDetail() {
  const { id } = useParams();
  const { data, loading, error } = useResource<Product>("/loan-products/" + id);
  return <><Link className="back" to="/">← Danh sách gói vay</Link><Notice error={error} />
    {loading && <p role="status">Đang tải gói vay…</p>}{data && <LoanForm key={data.id} product={data} />}</>;
}

function LoanForm({ product }: { product: Product }) {
  const { session } = useAuth();
  const [amount, setAmount] = useState(String(product.min_amount));
  const [term, setTerm] = useState(product.allowed_terms_months[0]);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [result, setResult] = useState<ApplicationDetail | null>(null);
  const { run, busy, error, setError } = useAction();
  function requestPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(async () => {
      const requested = Number(amount);
      if (!Number.isSafeInteger(requested) || requested <= 0) throw new Error("Nhập số tiền nguyên hợp lệ.");
      // Lịch tính ở Loan Service. UI chỉ hiển thị kết quả trả về.
      setPreview(null); setResult(null);
      setPreview(await api<Preview>(`/loan-products/${product.id}/preview`, {
        method: "POST", body: { requested_amount: requested, term_months: term },
      }));
    });
  }
  function submit() {
    if (!session || !preview || result) return;
    void run(async () => setResult(await api<ApplicationDetail>("/loan-applications", {
      token: session.token, method: "POST",
      body: { product_id: product.id, requested_amount: preview.requested_amount, term_months: preview.term_months },
    })));
  }
  function clear() { setPreview(null); setResult(null); setError(null); }
  return <>
    <Heading title={product.name} detail={`Lãi suất ${rate(product.annual_interest_rate)}/năm · Hạn mức ${money(product.min_amount)} – ${money(product.max_amount)}`} />
    <form className="panel inline-form" onSubmit={requestPreview}>
      <label>Số tiền muốn vay (VND)<input type="number" min={1} step={1} value={amount} required disabled={busy}
        onChange={event => { setAmount(event.target.value); clear(); }} /></label>
      <label>Kỳ hạn<select value={term} disabled={busy} onChange={event => { setTerm(Number(event.target.value)); clear(); }}>
        {product.allowed_terms_months.map(months => <option key={months} value={months}>{months} tháng</option>)}
      </select></label>
      <button className="primary" disabled={busy}>Xem lịch dự kiến</button>
    </form>
    <Notice error={error} />
    {preview && <section className="panel section-space">
      <div className="section-heading"><div><h2>Lịch trả góp dự kiến</h2><p>Ngày bắt đầu dự kiến {day(preview.loan_start_date)} · Lãi suất {rate(preview.annual_interest_rate)}/năm</p></div></div>
      <dl className="metrics">
        <div><dt>Tổng gốc</dt><dd>{money(preview.requested_amount)}</dd></div>
        <div><dt>Tổng lãi</dt><dd>{money(preview.total_interest)}</dd></div>
        <div><dt>Tổng phải trả</dt><dd>{money(preview.total_payable)}</dd></div>
      </dl>
      <Schedule rows={preview.schedule} />
      <div className="actions section-space">
        {session?.role === "CUSTOMER" && !result && <button className="primary" disabled={busy} onClick={submit}>Nộp đơn vay</button>}
        {!session && <Link className="button primary" to="/dang-nhap" state={{ next: `/goi-vay/${product.id}` }}>Đăng nhập để nộp đơn</Link>}
      </div>
      {result && <div className="notice" role="status"><Status value={result.status} /> {result.rejection_reason}
        <div className="actions"><Link to={`/don-vay/${result.id}`}>Xem chi tiết đơn</Link>
          {result.loan_id && <Link to={`/khoan-vay/${result.loan_id}`}>Mở khoản vay</Link>}</div>
      </div>}
    </section>}
  </>;
}
