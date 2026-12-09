import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Icon } from "../Icons";
import { useAuth } from "../auth";
import type { Page, Transaction } from "../types";
import { CustomerCode, EmptyState, Heading, Loading, money, Notice, Pager, stamp, Status, Table, useResource } from "../ui";

export function TransactionTable({ admin = false }: { admin?: boolean }) {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const { data, loading, error } = useResource<Page<Transaction>>(
    (admin ? "/admin" : "") + `/payment-transactions?offset=${offset}`, session?.token, revision,
  );
  return <>
    <div className="section-heading"><h2>Giao dịch</h2><button onClick={() => reload(revision + 1)}>Tải lại giao dịch</button></div>
    {loading && <Loading text="Đang tải giao dịch…" />}<Notice error={error} />
    {data?.items.length === 0 && <EmptyState icon="history" text="Chưa có giao dịch thanh toán." />}
    {data && data.items.length > 0 && <>
      <Table columns={[...(admin ? ["Mã khách hàng"] : []), "Thời gian", "Số tiền", "Trạng thái", "Chi tiết"]}>
        {data.items.map(row => <tr key={row.id}>{admin && <td><CustomerCode uuid={row.user_id} /></td>}<td>{stamp(row.created_at)}</td>
          <td className="numeric-emphasis">{money(row.amount)}</td><td><Status value={row.status} /></td>
          <td><Link to={`/giao-dich/${row.id}`}>Xem giao dịch</Link></td></tr>)}
      </Table><Pager {...data} change={setOffset} />
    </>}
  </>;
}

export function History() {
  return <><Heading title="Lịch sử thanh toán" detail="Tra cứu kết quả và số tiền của từng giao dịch." />
    <section className="panel"><TransactionTable /></section></>;
}

export function TransactionPage() {
  const { session } = useAuth();
  const { id } = useParams();
  const [revision, reload] = useState(0);
  const { data, loading, error } = useResource<Transaction>("/payment-transactions/" + id, session?.token, revision);
  return <>
    <Link to={session?.role === "ADMIN" ? "/quan-tri?tab=giao-dich" : "/giao-dich"} className="back">← Danh sách giao dịch</Link>
    <Heading title="Chi tiết giao dịch" action={<button onClick={() => reload(revision + 1)}>Cập nhật trạng thái</button>} />
    {loading && <Loading text="Đang tải giao dịch…" />}<Notice error={error} />
    {data && <div className="transaction-layout">
      <aside className="payment-receipt">
        <div className="receipt-head"><span className="feature-icon"><Icon name="history" /></span><Status value={data.status} /></div>
        <dl className="receipt-amount"><dt>Số tiền giao dịch</dt><dd>{money(data.amount)}</dd></dl>
      </aside>
      <section className="panel">
      <h2>Thông tin giao dịch</h2>
      <dl className="record-ids"><div><dt>Thời gian tạo</dt><dd>{stamp(data.created_at)}</dd></div>
        {data.completed_at && <div><dt>Hoàn tất</dt><dd>{stamp(data.completed_at)}</dd></div>}<div><dt>Mã giao dịch</dt><dd><code>{data.id}</code></dd></div>
        <div><dt>Mã kỳ trả góp</dt><dd><code>{data.installment_id}</code></dd></div>
        {data.failure_code && <div><dt>Mã lỗi</dt><dd><code>{data.failure_code}</code></dd></div>}</dl>
      {(data.status === "PENDING" || data.status === "REQUIRES_RECONCILIATION") &&
        <p className="notice">Kết quả đang được xác minh. Theo dõi tại đây hoặc cung cấp mã giao dịch cho người vận hành để đối soát.</p>}
      <Link className="button" to={`/khoan-vay/${data.loan_id}`}>Xem khoản vay</Link>
      </section>
    </div>}
  </>;
}
