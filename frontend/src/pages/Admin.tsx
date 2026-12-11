import { useState } from "react";
import { NavLink, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../Icons";
import { useAuth } from "../auth";
import { LOAN_TERMS, parseVnd, percentToRate, rateToPercent } from "../formats";
import { VndField } from "../formFields";
import type { Page, Product, ProductInput } from "../types";
import { EmptyState, Heading, Loading, money, Notice, Pager, rate, Status, Table, useAction, useResource } from "../ui";
import { ApplicationsTable, LoansTable } from "./Loans";
import { TransactionTable } from "./History";

const tabs = [
  ["goi-vay", "Gói vay", "products"], ["don-vay", "Đơn đã gửi", "file"],
  ["khoan-vay", "Khoản vay", "wallet"], ["giao-dich", "Giao dịch", "history"],
] as const;

export function Admin() {
  const [params] = useSearchParams();
  const tab = params.get("tab") ?? "goi-vay";
  return <>
    <Heading title="Quản trị khoản vay" detail="Quản lý gói vay và theo dõi các hồ sơ, khoản vay và giao dịch." />
    <div className="admin-layout">
    <nav className="tabs" aria-label="Mục quản trị">{tabs.map(([id, label, icon]) =>
      <NavLink key={id} to={`/quan-tri?tab=${id}`} end className={id === tab ? "selected" : "tab"}
        aria-current={id === tab ? "page" : false}><Icon name={icon} />{label}</NavLink>)}</nav>
    <section className="panel admin-data">
      {tab === "don-vay" ? <ApplicationsTable admin /> : tab === "khoan-vay" ? <LoansTable admin />
        : tab === "giao-dich" ? <TransactionTable admin /> : <ManageProducts />}
    </section>
    </div>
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
    {loading && <Loading text="Đang tải gói vay…" />}<Notice error={listError || error} />
    {data?.items.length === 0 && <EmptyState icon="products" text="Chưa có gói vay." />}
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
  const { run, busy, error, setError } = useAction();
  const existingTerms = product?.allowed_terms_months ?? [3, 6];
  const legacy = existingTerms.some(term => !LOAN_TERMS.some(allowed => allowed === term));
  return <form className="edit-form form-stack" onChange={() => setError(null)} onSubmit={event => {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    void run(async () => {
      const minimum = parseVnd(String(fields.get("min")));
      const maximum = parseVnd(String(fields.get("max")));
      if (maximum < minimum) throw new Error("Hạn mức tối đa phải lớn hơn hoặc bằng tối thiểu.");
      const allowed = LOAN_TERMS.filter(term => fields.getAll("terms").includes(String(term)));
      if (allowed.length === 0) throw new Error("Chọn ít nhất một kỳ hạn 3, 6 hoặc 12 tháng.");
      // Sửa thông tin không đụng is_active. Bật/Tắt có PATCH riêng ngoài form.
      const body: Omit<ProductInput, "is_active"> = {
        name: String(fields.get("name")).trim(), min_amount: minimum, max_amount: maximum,
        annual_interest_rate: percentToRate(String(fields.get("rate"))), allowed_terms_months: allowed,
      };
      await api("/admin/loan-products" + (product ? "/" + product.id : ""), {
        token, method: product ? "PATCH" : "POST",
        body: product ? body : { ...body, is_active: fields.has("active") },
      });
      saved(product ? "Đã cập nhật gói vay." : "Đã tạo gói vay.");
    });
  }}>
    <h3>{product ? "Sửa gói vay" : "Gói vay mới"}</h3>
    <label>Tên gói<input name="name" defaultValue={product?.name} maxLength={150} required /></label>
    <div className="field-grid">
      <VndField name="min" label="Tối thiểu (VND)" initial={product ? String(product.min_amount) : ""} />
      <VndField name="max" label="Tối đa (VND)" initial={product ? String(product.max_amount) : ""} />
      <label>Lãi suất năm (%)<input name="rate" inputMode="decimal" defaultValue={product ? rateToPercent(product.annual_interest_rate) : "12"} required />
        <small>Ví dụ 12 hoặc 12,3456. Dùng dấu phẩy hoặc chấm thập phân.</small></label>
    </div>
    <fieldset className="term-choices"><legend>Kỳ hạn (tháng)</legend>
      {legacy && <p className="notice">Kỳ hạn đã lưu: {existingTerms.join(", ")}. Chọn lại kỳ hạn hợp lệ trước khi lưu.</p>}
      <div className="actions">{LOAN_TERMS.map(term => <label className="check" key={term}>
        <input type="checkbox" name="terms" value={term} defaultChecked={!legacy && existingTerms.includes(term)} />{term} tháng
      </label>)}</div>
    </fieldset>
    {!product && <label className="check"><input type="checkbox" name="active" defaultChecked />Kích hoạt gói vay</label>}
    <Notice error={error} /><div className="actions"><button className="primary" disabled={busy}>Lưu gói vay</button>
      <button type="button" disabled={busy} onClick={cancel}>Đóng</button></div>
  </form>;
}
