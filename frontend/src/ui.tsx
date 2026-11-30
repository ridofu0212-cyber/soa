import { useEffect, useRef, useState, type ReactNode } from "react";
import { ApiError, api } from "./api";

const vnd = new Intl.NumberFormat("vi-VN");
export const money = (amount: number) => vnd.format(amount) + " ₫";
export const rate = (value: string) => (Number(value) * 100).toLocaleString("vi-VN", { maximumFractionDigits: 4 }) + "%";
export const day = (iso: string) => iso.split("-").reverse().join("/");
export const stamp = (iso: string) => new Date(iso).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" });

const statuses: Record<string, string> = {
  ACTIVE: "Đang hoạt động", INACTIVE: "Đã tắt", CLOSED: "Đã tất toán", APPROVED: "Đã duyệt",
  REJECTED: "Từ chối", PENDING: "Đang xử lý", PAID: "Đã trả", UNPAID: "Chưa trả", OVERDUE: "Quá hạn",
  SUCCESS: "Thành công", FAILED: "Thất bại", REQUIRES_RECONCILIATION: "Cần đối soát",
};
export function Status({ value }: { value: string }) {
  return <span className={"pill " + value.toLowerCase()}>{statuses[value] || value}</span>;
}

export function Notice({ error }: { error: unknown }) {
  if (!error) return null;
  const issue = error instanceof Error ? error : new Error("Đã xảy ra lỗi.");
  return <div className="notice error" role="alert">
    {issue.message}
    {issue instanceof ApiError && issue.requestId && <small>Mã yêu cầu <code>{issue.requestId}</code></small>}
  </div>;
}

export function Heading({ title, detail, action }: { title: string; detail?: string; action?: ReactNode }) {
  return <div className="heading"><div><h1>{title}</h1>{detail && <p>{detail}</p>}</div>{action}</div>;
}

export function Table({ columns, children }: { columns: string[]; children: ReactNode }) {
  return <div className="table-scroll" tabIndex={0} role="region" aria-label="Bảng dữ liệu">
    <table><thead><tr>{columns.map(label => <th key={label} scope="col">{label}</th>)}</tr></thead>
      <tbody>{children}</tbody>
    </table>
  </div>;
}

export function Pager({ total, limit, offset, change }: {
  total: number; limit: number; offset: number; change: (value: number) => void;
}) {
  if (total <= limit && offset === 0) return null;
  return <div className="pager"><span>{offset + 1}–{Math.min(offset + limit, total)} / {total}</span>
    <button disabled={!offset} onClick={() => change(Math.max(0, offset - limit))}>Trang trước</button>
    <button disabled={offset + limit >= total} onClick={() => change(offset + limit)}>Trang sau</button>
  </div>;
}

export function useResource<T>(path: string, token?: string, revision = 0) {
  const [state, setState] = useState<{ path: string; data?: T; error?: unknown }>({ path: "" });
  useEffect(() => {
    const controller = new AbortController();
    setState({ path });
    api<T>(path, { token, signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) setState({ path, data }); },
      error => { if (!controller.signal.aborted) setState({ path, error }); },
    );
    return () => controller.abort();
  }, [path, token, revision]);
  const current = state.path === path ? state : { path };
  return { ...current, loading: current.data === undefined && !current.error };
}

// Ref chặn lần gọi thứ hai ngay trong cùng tick, trước lúc nút kịp render lại.
export function useAction() {
  const lock = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  async function run(action: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    setBusy(true);
    setError(null);
    try { await action(); } catch (cause) { setError(cause); }
    finally { lock.current = false; setBusy(false); }
  }
  return { busy, error, run, setError };
}

export function useCountdown(until: number) {
  const [now, setNow] = useState(Date.now);
  useEffect(() => {
    setNow(Date.now());
    const timer = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(timer);
  }, [until]);
  return Math.max(0, Math.ceil((until - now) / 1000));
}
