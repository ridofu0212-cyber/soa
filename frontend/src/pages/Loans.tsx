import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useAuth } from "../auth";
import type { Application, ApplicationDetail, Installment, Loan, Page } from "../types";
import { CustomerCode, day, Heading, money, Notice, Pager, rate, stamp, Status, Table, useResource } from "../ui";
import { Schedule } from "./Products";

export function ApplicationsTable({ admin = false }: { admin?: boolean }) {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const { data, loading, error } = useResource<Page<Application>>(
    (admin ? "/admin" : "") + `/loan-applications?offset=${offset}`, session?.token, revision,
  );
  return <>
    <div className="section-heading"><h2>Đơn đã gửi</h2><button onClick={() => reload(revision + 1)}>Tải lại đơn</button></div>
    {loading && <p role="status">Đang tải đơn vay…</p>}<Notice error={error} />
    {data?.items.length === 0 && <p>Chưa có đơn vay.</p>}
    {data && data.items.length > 0 && <>
      <Table columns={[...(admin ? ["Mã khách hàng"] : []), "Ngày gửi", "Số tiền", "Kỳ hạn", "Trạng thái", "Chi tiết"]}>
        {data.items.map(row => <tr key={row.id}>{admin && <td><CustomerCode uuid={row.user_id} /></td>}<td>{stamp(row.submitted_at)}</td>
          <td>{money(row.requested_amount)}</td><td>{row.term_months} tháng</td>
          <td><Status value={row.status} /></td><td><Link to={`/don-vay/${row.id}`}>Xem đơn</Link></td></tr>)}
      </Table><Pager {...data} change={setOffset} />
    </>}
  </>;
}

export function LoansTable({ admin = false }: { admin?: boolean }) {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const { data, loading, error } = useResource<Page<Loan>>(
    (admin ? "/admin" : "") + `/loans?offset=${offset}`, session?.token, revision,
  );
  return <>
    <div className="section-heading"><h2>Danh sách khoản vay</h2><button onClick={() => reload(revision + 1)}>Tải lại khoản vay</button></div>
    {loading && <p role="status">Đang tải khoản vay…</p>}<Notice error={error} />
    {data?.items.length === 0 && <p>Chưa có khoản vay. {!admin && <Link to="/">Xem các gói vay</Link>}</p>}
    {data && data.items.length > 0 && <>
      <Table columns={[...(admin ? ["Mã khách hàng"] : []), "Ngày bắt đầu", "Gốc ban đầu", "Dư nợ gốc", "Trạng thái", "Chi tiết"]}>
        {data.items.map(row => <tr key={row.id}>{admin && <td><CustomerCode uuid={row.user_id} /></td>}<td>{day(row.loan_start_date)}</td>
          <td>{money(row.principal_amount)}</td><td>{money(row.outstanding_principal)}</td>
          <td><Status value={row.status} /></td><td><Link to={`/khoan-vay/${row.id}`}>Xem khoản vay</Link></td></tr>)}
      </Table><Pager {...data} change={setOffset} />
    </>}
  </>;
}

export function MyLoans() {
  const { applicationRevision } = useAuth();
  return <><Heading title="Khoản vay của tôi" detail="Theo dõi dư nợ, các kỳ đến hạn và kết quả đơn đã gửi."
    action={<Link className="button primary" to="/">Xem gói vay</Link>} />
    <section className="panel"><LoansTable key={applicationRevision} /></section>
    <section className="panel section-space"><ApplicationsTable key={applicationRevision} /></section>
  </>;
}

export function ApplicationPage() {
  const { session } = useAuth();
  const { id } = useParams();
  const { data, loading, error } = useResource<ApplicationDetail>("/loan-applications/" + id, session?.token);
  const admin = session?.role === "ADMIN";
  return <>
    <Link className="back" to={admin ? "/quan-tri?tab=don-vay" : "/khoan-vay"}>← {admin ? "Quản trị" : "Khoản vay của tôi"}</Link>
    <Heading title="Chi tiết đơn vay" />
    {loading && <p role="status">Đang tải đơn…</p>}<Notice error={error} />
    {data && <section className="panel">
      <p className="actions"><Status value={data.status} /> <span>Ngày gửi {stamp(data.submitted_at)}</span></p>
      <dl className="metrics"><div><dt>Số tiền đề nghị</dt><dd>{money(data.requested_amount)}</dd></div>
        <div><dt>Kỳ hạn</dt><dd>{data.term_months} tháng</dd></div></dl>
      {data.rejection_reason && <p className="notice">{data.rejection_reason}</p>}
      {data.loan_id && <Link to={`/khoan-vay/${data.loan_id}`} className="button primary">Mở khoản vay</Link>}
      {data.schedule && <div className="section-space"><h2>Lịch trả góp</h2><Schedule rows={data.schedule} /></div>}
    </section>}
  </>;
}

export function LoanPage() {
  const { session } = useAuth();
  const { id } = useParams();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const loan = useResource<Loan>(`/loans/${id}`, session?.token, revision);
  const installments = useResource<Page<Installment>>(`/loans/${id}/installments?offset=${offset}`, session?.token, revision);
  const admin = session?.role === "ADMIN";
  return <>
    <Link className="back" to={admin ? "/quan-tri?tab=khoan-vay" : "/khoan-vay"}>← {admin ? "Quản trị" : "Khoản vay của tôi"}</Link>
    <Heading title="Chi tiết khoản vay" action={<button onClick={() => reload(revision + 1)}>Cập nhật dữ liệu</button>} />
    {loan.loading && <p role="status">Đang tải khoản vay…</p>}<Notice error={loan.error} />
    {loan.data && <section className="panel loan-summary">
      <div className="actions"><Status value={loan.data.status} /><span>{loan.data.term_months} tháng · {rate(loan.data.annual_interest_rate)}/năm</span></div>
      <dl className="metrics"><div><dt>Dư nợ gốc</dt><dd>{money(loan.data.outstanding_principal)}</dd></div>
        <div><dt>Gốc ban đầu</dt><dd>{money(loan.data.principal_amount)}</dd></div>
        <div><dt>Ngày bắt đầu</dt><dd>{day(loan.data.loan_start_date)}</dd></div></dl>
      <Link to={`/don-vay/${loan.data.application_id}`}>Xem đơn vay</Link>
    </section>}
    <section className="panel section-space">
      <h2>Lịch trả góp</h2>
      {installments.loading && <p role="status">Đang tải lịch trả góp…</p>}<Notice error={installments.error} />
      {installments.data?.items.length === 0 && <p>Chưa có kỳ trả góp.</p>}
      {installments.data && installments.data.items.length > 0 && <>
        <Table columns={["Kỳ", "Đến hạn", "Tiền gốc", "Tiền lãi", "Tổng đến hạn", "Trạng thái", ...(admin ? [] : ["Thanh toán"])]}>
          {installments.data.items.map(row => <tr key={row.id}><td>{row.installment_number}</td><td>{day(row.due_date)}</td>
            <td>{money(row.principal_due)}</td><td>{money(row.interest_due)}</td><td>{money(row.total_due)}</td>
            <td><Status value={row.status} /></td>
            {!admin && <td>{row.is_payable ? <Link to={`/khoan-vay/thanh-toan/${row.id}`} aria-label={`Thanh toán kỳ ${row.installment_number}`}>Thanh toán</Link> : "—"}</td>}</tr>)}
        </Table><Pager {...installments.data} change={setOffset} />
      </>}
    </section>
  </>;
}
