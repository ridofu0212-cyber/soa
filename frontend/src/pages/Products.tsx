import { useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../Icons";
import { useAuth } from "../auth";
import { LOAN_TERMS, parseVnd } from "../formats";
import { VndField } from "../formFields";
import type { ApplicationDetail, Page, Preview, Product, ScheduleRow } from "../types";
import { day, EmptyState, Heading, Loading, money, Notice, Pager, rate, Status, Table, useAction, useResource } from "../ui";

export function Products() {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const result = useResource<Page<Product>>(`/loan-products?limit=12&offset=${offset}`, undefined, revision);
  return <>
    <section className="products-banner" aria-labelledby="products-title">
      <div>
        <h1 id="products-title">Các gói vay đang mở</h1>
        <p>So sánh hạn mức, lãi suất và kỳ hạn trước khi nộp đơn.</p>
        {session?.role === "CUSTOMER" && <Link to="/khoan-vay">Khoản vay của tôi <span aria-hidden="true">→</span></Link>}
      </div>
      <img src="/illustrations/products.svg" width={324} height={152} alt="" />
    </section>
    <section className="section-space" aria-label="Danh sách gói vay">
      {result.loading && <Loading text="Đang tải gói vay…" />}
      <Notice error={result.error} />
      {Boolean(result.error) && <button onClick={() => reload(revision + 1)}>Tải lại</button>}
      {result.data?.items.length === 0 && <EmptyState icon="products" text="Hiện chưa có gói vay nào đang mở." />}
      <div className="product-grid">{result.data?.items.map(product => <article className="product-card" key={product.id}>
        <div className="product-title"><span className="feature-icon"><Icon name="wallet" /></span><h3>{product.name}</h3></div>
        <dl className="product-facts">
          <div className="product-rate"><dt>Lãi suất năm</dt><dd>{rate(product.annual_interest_rate)}</dd></div>
          <div><dt>Hạn mức</dt><dd>{money(product.min_amount)} – {money(product.max_amount)}</dd></div>
          <div><dt>Kỳ hạn</dt><dd>{product.allowed_terms_months.join(" / ")} tháng</dd></div>
        </dl>
        <Link to={`/goi-vay/${product.id}`} className="product-link" aria-label={`Xem gói ${product.name}`}>Xem gói vay <Icon name="arrow" /></Link>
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
    {loading && <Loading text="Đang tải gói vay…" />}{data && <LoanForm key={data.id} product={data} />}</>;
}

function LoanForm({ product }: { product: Product }) {
  const { session, applicationSaved } = useAuth();
  const terms = LOAN_TERMS.filter(term => product.allowed_terms_months.includes(term));
  const [amount, setAmount] = useState(String(product.min_amount));
  const [term, setTerm] = useState<number | undefined>(terms[0]);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [result, setResult] = useState<ApplicationDetail | null>(null);
  const { run, busy, error, setError } = useAction();
  function requestPreview(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void run(async () => {
      const requested = parseVnd(amount);
      // Lịch tính ở Loan Service. UI chỉ hiển thị kết quả trả về.
      setPreview(null); setResult(null);
      setPreview(await api<Preview>(`/loan-products/${product.id}/preview`, {
        method: "POST", body: { requested_amount: requested, term_months: term },
      }));
    });
  }
  function submit() {
    if (session?.role !== "CUSTOMER" || !preview || result) return;
    void run(async () => {
      const saved = await api<ApplicationDetail>("/loan-applications", {
        token: session.token, method: "POST",
        body: { product_id: product.id, requested_amount: preview.requested_amount, term_months: preview.term_months },
      });
      setResult(saved);
      applicationSaved(session.userId);
    });
  }
  function clear() { setPreview(null); setResult(null); setError(null); }
  return <>
    <Heading title={product.name} detail="Xem lịch trả góp dự kiến trước khi quyết định nộp đơn." />
    <div className="product-detail-grid">
      <aside className="product-terms">
        <span className="feature-icon"><Icon name="products" /></span>
        <h2>Điều kiện gói vay</h2>
        <dl><div><dt>Lãi suất năm</dt><dd>{rate(product.annual_interest_rate)}</dd></div>
          <div><dt>Hạn mức</dt><dd>{money(product.min_amount)} – {money(product.max_amount)}</dd></div>
          <div><dt>Kỳ hạn</dt><dd>{terms.length ? terms.join(" / ") + " tháng" : "Chưa có kỳ hạn hợp lệ"}</dd></div></dl>
      </aside>
      <form className="panel quote-form form-stack" onSubmit={requestPreview}>
        <div><h2>Tính lịch dự kiến</h2><p>Chọn số tiền và kỳ hạn bạn muốn xem.</p></div>
      <VndField label="Số tiền muốn vay (VND)" initial={String(product.min_amount)} disabled={busy}
        changed={value => { setAmount(value); clear(); }} />
      <label>Kỳ hạn<select value={term ?? ""} disabled={busy || terms.length === 0} onChange={event => { setTerm(Number(event.target.value)); clear(); }}>
        {terms.length === 0 && <option value="">Chưa có kỳ hạn hợp lệ</option>}
        {terms.map(months => <option key={months} value={months}>{months} tháng</option>)}
      </select></label>
        <button className="primary" disabled={busy || term === undefined}>Xem lịch dự kiến <Icon name="arrow" /></button>
      </form>
    </div>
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
      </div>
      {result && <div className="notice" role="status"><Status value={result.status} /> {result.rejection_reason}
        <div className="actions"><Link to={`/don-vay/${result.id}`}>Xem chi tiết đơn</Link>
          <Link to="/khoan-vay">Về khoản vay của tôi</Link>
          {result.loan_id && <Link to={`/khoan-vay/${result.loan_id}`}>Mở khoản vay</Link>}</div>
      </div>}
    </section>}
  </>;
}
