import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon, type IconName } from "./Icons";
import { ApiError, api } from "./api";
import { customerCode, rateToPercent } from "./formats";

export { day, stamp } from "./formats";

const vnd = new Intl.NumberFormat("vi-VN");
export const money = (amount: number) => vnd.format(amount) + " ₫";
export const rate = (value: string) => rateToPercent(value) + "%";

export function CustomerCode({ uuid }: { uuid: string }) {
  const fullId = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(uuid);
      setMessage("Đã sao chép UUID.");
    } catch {
      fullId.current?.focus();
      fullId.current?.select();
      setMessage("UUID đã được chọn. Nhấn Ctrl+C hoặc dùng chức năng sao chép của thiết bị.");
    }
  }
  return <details className="customer-code" onToggle={event => { if (!event.currentTarget.open) setMessage(""); }}>
    <summary aria-label={`${customerCode(uuid)}, xem UUID khách hàng`}>{customerCode(uuid)}</summary>
    <div className="customer-id-value">
      <small>Mã rút gọn có thể trùng. Tra cứu bằng UUID đầy đủ.</small>
      <label>UUID khách hàng<input ref={fullId} readOnly value={uuid} /></label>
      <button type="button" onClick={() => void copy()}>Sao chép UUID</button>
      {message && <small role="status">{message}</small>}
    </div>
  </details>;
}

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
  return <div className="notice error" role="alert"><Icon name="alert" />
    <div>{issue.message}
      {issue instanceof ApiError && issue.requestId && <small>Mã yêu cầu <code>{issue.requestId}</code></small>}</div>
  </div>;
}

export function Loading({ text }: { text: string }) {
  return <p className="loading-state" role="status"><span aria-hidden="true" />{text}</p>;
}

export function EmptyState({ icon = "file", text, action }: { icon?: IconName; text: string; action?: ReactNode }) {
  return <div className="empty-state"><span className="feature-icon"><Icon name={icon} /></span>
    <p>{text}</p>{action}
  </div>;
}

export function Heading({ title, detail, action }: { title: string; detail?: string; action?: ReactNode }) {
  return <div className="heading"><div><h1>{title}</h1>{detail && <p>{detail}</p>}</div>{action && <div className="heading-action">{action}</div>}</div>;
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
  const [state, setState] = useState<{ path: string; token?: string; revision: number; data?: T; error?: unknown }>();
  useEffect(() => {
    const controller = new AbortController();
    const key = { path, token, revision };
    setState(key);
    api<T>(path, { token, signal: controller.signal }).then(
      data => { if (!controller.signal.aborted) setState({ ...key, data }); },
      error => { if (!controller.signal.aborted) setState({ ...key, error }); },
    );
    return () => controller.abort();
  }, [path, token, revision]);
  const current = state?.path === path && state.token === token && state.revision === revision ? state : undefined;
  return { data: current?.data, error: current?.error, loading: current?.data === undefined && !current?.error };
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
