import { useState } from "react";
import { NavLink, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import type { Page, Product, ProductInput } from "../types";
import { Heading, money, Notice, Pager, rate, Status, Table, useAction, useResource } from "../ui";
import { ApplicationsTable, LoansTable } from "./Loans";
import { TransactionTable } from "./History";

const tabs = [
  ["goi-vay", "Gói vay"], ["don-vay", "Đơn đã gửi"], ["khoan-vay", "Khoản vay"], ["giao-dich", "Giao dịch"],
];

export function Admin() {
  const [params] = useSearchParams();
  const tab = params.get("tab") ?? "goi-vay";
  return <>
    <Heading title="Quản trị khoản vay" detail="Quản lý gói vay và theo dõi các hồ sơ, khoản vay và giao dịch." />
    <nav className="tabs" aria-label="Mục quản trị">{tabs.map(([id, label]) =>
      <NavLink key={id} to={`/quan-tri?tab=${id}`} end className={id === tab ? "selected" : "tab"}
        aria-current={id === tab ? "page" : false}>{label}</NavLink>)}</nav>
    <section className="panel section-space">
      {tab === "don-vay" ? <ApplicationsTable admin /> : tab === "khoan-vay" ? <LoansTable admin />
        : tab === "giao-dich" ? <TransactionTable admin /> : <ManageProducts />}
    </section>
  </>;
}

function ManageProducts() {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const [revision, reload] = useState(0);
  const [editing, setEditing] = useState<Product | "new" | null>(null);
  const [feedback, setFeedback] = useState("");
  const { run, busy, error } = useAction();
  const { data, loading, error: listError } = useResource<Page<Product>>(`/admin/loan-products?offset=${offset}`, session?.token, revision);
  function updated(message: string) { setEditing(null); setFeedback(message); reload(value => value + 1); }
  return <>
    <div className="section-heading"><h2>Quản lý gói vay</h2>
      <button className="primary" disabled={Boolean(editing) || busy} onClick={() => { setFeedback(""); setEditing("new"); }}>Tạo gói vay</button>
    </div>
    {feedback && <p className="notice success" role="status">{feedback}</p>}
    {editing && <EditProduct key={editing === "new" ? "new" : editing.id} token={session!.token}
      product={editing === "new" ? undefined : editing} cancel={() => setEditing(null)} saved={updated} />}
    {loading && <p role="status">Đang tải gói vay…</p>}<Notice error={listError || error} />
    {data?.items.length === 0 && <p>Chưa có gói vay.</p>}
    {data && data.items.length > 0 && <>
      <Table columns={["Gói vay", "Hạn mức", "Lãi suất năm", "Kỳ hạn", "Trạng thái", "Thao tác"]}>
        {data.items.map(product => <tr key={product.id}><td><strong>{product.name}</strong></td>
          <td>{money(product.min_amount)} – {money(product.max_amount)}</td><td>{rate(product.annual_interest_rate)}</td>
          <td>{product.allowed_terms_months.join(" / ")} tháng</td><td><Status value={product.is_active ? "ACTIVE" : "INACTIVE"} /></td>
          <td><div className="actions">
            <button disabled={Boolean(editing) || busy} onClick={() => { setFeedback(""); setEditing(product); }}>Sửa</button>
            <button disabled={Boolean(editing) || busy} onClick={() => void run(async () => {
              await api(`/admin/loan-products/${product.id}`, {
                token: session?.token, method: "PATCH", body: { is_active: !product.is_active },
              });
              updated(product.is_active ? "Đã tắt gói vay." : "Đã bật gói vay.");
            })}>{product.is_active ? "Tắt" : "Bật"}</button>
          </div></td></tr>)}
      </Table><Pager {...data} change={setOffset} />
    </>}
  </>;
}

function EditProduct({ product, token, cancel, saved }: {
  product?: Product; token: string; cancel: () => void; saved: (message: string) => void;
}) {
  const { run, busy, error } = useAction();
  return <form className="edit-form form-stack" onSubmit={event => {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void run(async () => {
      const minimum = Number(fields.get("min"));
      const maximum = Number(fields.get("max"));
      const allowed = String(fields.get("terms")).split(",").map(part => Number(part.trim()));
      if (!Number.isSafeInteger(minimum) || !Number.isSafeInteger(maximum) || minimum <= 0 || maximum < minimum)
        throw new Error("Hạn mức phải là số nguyên VND và Tối đa phải lớn hơn hoặc bằng Tối thiểu.");
      if (allowed.some(term => !Number.isInteger(term) || term <= 0) || new Set(allowed).size !== allowed.length)
        throw new Error("Kỳ hạn cần là các số tháng dương, phân cách bằng dấu phẩy và không trùng.");
      const body: ProductInput = {
        name: String(fields.get("name")).trim(), min_amount: minimum, max_amount: maximum,
        annual_interest_rate: String(fields.get("rate")).trim(), allowed_terms_months: allowed,
        is_active: fields.has("active"),
      };
      await api("/admin/loan-products" + (product ? "/" + product.id : ""), {
        token, method: product ? "PATCH" : "POST", body,
      });
      saved(product ? "Đã cập nhật gói vay." : "Đã tạo gói vay.");
    });
  }}>
    <h3>{product ? "Sửa gói vay" : "Gói vay mới"}</h3>
    <label>Tên gói<input name="name" defaultValue={product?.name} maxLength={150} required /></label>
    <div className="field-grid">
      <label>Tối thiểu (VND)<input type="number" name="min" min={1} defaultValue={product?.min_amount} required /></label>
      <label>Tối đa (VND)<input type="number" name="max" min={1} defaultValue={product?.max_amount} required /></label>
      <label>Lãi suất năm (tỷ lệ)<input name="rate" inputMode="decimal" defaultValue={product?.annual_interest_rate ?? "0.12"}
        pattern="[0-9]+([.][0-9]{1,6})?" title="Ví dụ 0.12 là 12%/năm" required /><small>Ví dụ 0.12 là 12%/năm.</small></label>
      <label>Kỳ hạn (tháng)<input name="terms" defaultValue={product?.allowed_terms_months.join(", ") ?? "3, 6"} required /></label>
    </div>
    <label className="check"><input type="checkbox" name="active" defaultChecked={product?.is_active ?? true} />Hiển thị gói cho Customer</label>
    <Notice error={error} /><div className="actions"><button className="primary" disabled={busy}>Lưu gói vay</button>
      <button type="button" disabled={busy} onClick={cancel}>Đóng</button></div>
  </form>;
}
