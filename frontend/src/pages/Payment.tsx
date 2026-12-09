import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api } from "../api";
import { Icon } from "../Icons";
import { useAuth } from "../auth";
import type { Installment, Page, Transaction } from "../types";
import { day, Heading, Loading, money, Notice, Status, useAction, useCountdown, useResource } from "../ui";

type Challenge = { challenge_id: string; expires_at: string };
type Authorization = { payment_authorization: string; authorization_expires_at: string };
type Submission = { key: string; body: { installment_id: string; payment_authorization: string } };
type Marker = { key: string; installment: string; tx?: string };
const terminal = (transaction: Transaction) => ["SUCCESS", "FAILED"].includes(transaction.status);

function loadMarker(storage: string, installment: string): Marker | null {
  try {
    const marker = JSON.parse(sessionStorage.getItem(storage) ?? "null");
    if (marker?.installment === installment && typeof marker.key === "string") return marker;
  } catch { /* Dữ liệu trình duyệt không hợp lệ. */ }
  return null;
}

export function Payment() {
  const { session } = useAuth();
  const { id } = useParams();
  const { data, loading, error } = useResource<Installment>("/installments/" + id, session?.token);
  return <>
    <Link className="back" to={data ? `/khoan-vay/${data.loan_id}` : "/khoan-vay"}>← Về khoản vay</Link>
    <Heading title="Thanh toán kỳ trả góp" detail="Xác minh bằng mã gửi đến email của tài khoản." />
    {loading && <Loading text="Đang kiểm tra kỳ trả góp…" />}<Notice error={error} />
    {data && <PaymentForm key={data.id} initial={data} token={session!.token} userId={session!.userId} />}
  </>;
}

function PaymentForm({ initial, token, userId }: { initial: Installment; token: string; userId: string }) {
  const [item, setItem] = useState(initial);
  const id = item.id;
  const storage = `f168.payment.${userId}.${id}`;
  const submission = useRef<Submission | null>(null);
  const [marker, setMarker] = useState(() => loadMarker(storage, id));
  const [transaction, setTransaction] = useState<Transaction | null>(null);
  const [challenge, setChallenge] = useState<Challenge | null>(null);
  const [otp, setOtp] = useState("");
  const [ticket, setTicket] = useState<Authorization | null>(null);
  const [resendAt, setResendAt] = useState(0);
  const [checked, setChecked] = useState(false);
  const resend = useCountdown(resendAt);
  const expires = useCountdown(challenge ? Date.parse(challenge.expires_at) : 0);
  const ticketExpires = useCountdown(ticket ? Date.parse(ticket.authorization_expires_at) : 0);
  const { busy, error, run } = useAction();

  function remember(value: Marker | null) {
    // Chỉ ghi dấu kiểm tra. Mã OTP và authorization tuyệt đối không nằm trong storage.
    if (value) sessionStorage.setItem(storage, JSON.stringify(value));
    else sessionStorage.removeItem(storage);
    setMarker(value);
  }

  async function refreshStatus() {
    const current = loadMarker(storage, id);
    const fresh = await api<Installment>("/installments/" + id, { token });
    setItem(fresh);
    if (current?.tx) {
      const existing = await api<Transaction>("/payment-transactions/" + current.tx, { token });
      setTransaction(existing);
      if (terminal(existing)) { remember(null); submission.current = null; }
    } else if (current) {
      // Khi mất vé sau reload, tra lịch sử để theo dõi, tuyệt đối không dựng payload mới.
      let offset = 0;
      let matching: Transaction | undefined;
      while (!matching) {
        const page = await api<Page<Transaction>>(`/payment-transactions?limit=100&offset=${offset}`, { token });
        matching = page.items.find(row => row.installment_id === id && row.status !== "FAILED");
        offset += page.limit;
        if (page.items.length === 0 || offset >= page.total) break;
      }
      if (matching) {
        setTransaction(matching);
        if (!terminal(matching)) remember({ ...current, tx: matching.id });
      }
      if (fresh.status === "PAID") { remember(null); submission.current = null; }
    }
    setChecked(true);
  }

  useEffect(() => {
    if (loadMarker(storage, id)) void run(refreshStatus);
    // Chỉ kiểm dấu khi vừa vào kỳ. Các lần sau dùng nút Cập nhật.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storage]);

  function requestCode() {
    if (marker || !item.is_payable) return;
    void run(async () => {
      try {
        const next = await api<Challenge>("/payment-otp-requests", { token, method: "POST", body: { installment_id: id } });
        setChallenge(next); setOtp(""); setTicket(null);
        setResendAt(Date.now() + 60_000);
      } catch (cause) {
        if (cause instanceof ApiError && (cause.status === 429 || cause.code === "EMAIL_DELIVERY_FAILED")) {
          setResendAt(Date.now() + 60_000);
          if (cause.code === "EMAIL_DELIVERY_FAILED") { setChallenge(null); setOtp(""); setTicket(null); }
        }
        throw cause;
      }
    });
  }

  function pay() {
    void run(async () => {
      let sent = submission.current;
      if (!sent && ticket && Date.parse(ticket.authorization_expires_at) > Date.now() && !marker) {
        sent = { key: crypto.randomUUID(), body: { installment_id: id, payment_authorization: ticket.payment_authorization } };
        remember({ key: sent.key, installment: id });
        submission.current = sent;
        setTicket(null); setChallenge(null);
      }
      if (!sent) return;
      // Kể cả khi bị timeout, lần bấm lại dùng cùng key và đúng body lần đầu.
      try {
        const result = await api<Transaction>("/payment-transactions", {
          token, method: "POST", key: sent.key, body: sent.body,
        });
        setTransaction(result);
        if (terminal(result)) { remember(null); submission.current = null; }
        else remember({ key: sent.key, installment: id, tx: result.id });
        setItem(await api<Installment>("/installments/" + id, { token }));
      } catch (cause) {
        // Một vé bị từ chối rõ ràng trước tạo giao dịch cho phép bắt đầu lại.
        // Lỗi kết nối/503 hoặc conflict key giữ nguyên dấu và payload.
        if (cause instanceof ApiError && ["INVALID_PAYMENT_AUTHORIZATION", "INSTALLMENT_NOT_PAYABLE", "INSTALLMENT_NOT_FOUND"].includes(cause.code)) {
          const snapshot = await api<Installment>("/installments/" + id, { token });
          setItem(snapshot);
          remember(null);
          submission.current = null;
        }
        throw cause;
      }
    });
  }

  const step = transaction || marker || item.status === "PAID" ? 3 : ticket ? 2 : challenge ? 1 : 0;
  const steps = ["Gửi OTP", "Xác minh", "Xác nhận", "Kết quả"];
  return <div className="payment-layout">
    <aside className="payment-receipt" aria-labelledby="receipt-title">
      <div className="receipt-head"><div className="feature-icon"><Icon name="wallet" /></div><Status value={item.status} /></div>
      <h2 id="receipt-title">Kỳ {item.installment_number}</h2>
      <dl className="receipt-amount"><dt>Tổng đến hạn</dt><dd>{money(item.total_due)}</dd></dl>
      <dl className="receipt-lines"><div><dt>Đến hạn</dt><dd>{day(item.due_date)}</dd></div>
        <div><dt>Tiền gốc</dt><dd>{money(item.principal_due)}</dd></div>
        <div><dt>Tiền lãi</dt><dd>{money(item.interest_due)}</dd></div></dl>
      <p className="receipt-note">Thanh toán mô phỏng</p>
    </aside>
    <section className="panel payment-controls">
      <ol className="payment-steps" aria-label="Các bước thanh toán">
        {steps.map((label, index) => <li key={label} aria-current={step === index ? "step" : undefined}
          className={step > index ? "past-step" : undefined}>
          <span aria-hidden="true">{step > index ? <Icon name="check" /> : index + 1}</span>{label}
        </li>)}
      </ol>
      <div className="payment-stage">
        <h2>{["Nhận mã qua email", "Nhập mã thanh toán", "Xác nhận số tiền", "Trạng thái thanh toán"][step]}</h2>
        {step === 0 && item.is_payable && <p>Gửi mã đến email đã xác minh của tài khoản.</p>}
      </div>
      <Notice error={error} />
      {transaction && <div className="notice" role="status"><Status value={transaction.status} />{" "}
        <Link to={`/giao-dich/${transaction.id}`}>Xem giao dịch</Link>
        {transaction.failure_code && <p>Mã lỗi <code>{transaction.failure_code}</code></p>}
        {transaction.status === "SUCCESS" && <p>Kỳ đã thanh toán. Mở khoản vay để xem dư nợ mới từ máy chủ.</p>}
      </div>}
      {marker && <>
        <p className="notice" role="status">{submission.current
          ? "Đã gửi yêu cầu. Nếu kết quả chưa rõ, gửi lại đúng yêu cầu hoặc cập nhật trạng thái."
          : "Phiên trước đã gửi yêu cầu cho kỳ này. Hãy đối chiếu lịch sử và trạng thái kỳ trước khi trả lại."}</p>
        {!submission.current && checked && !transaction && item.status !== "PAID" &&
          <p>Chưa xác định được giao dịch. Hãy theo dõi lịch sử hoặc liên hệ người vận hành để kiểm tra.</p>}
        <div className="actions">
          {submission.current && <button className="primary" disabled={busy} onClick={pay}>Gửi lại cùng giao dịch</button>}
          <button disabled={busy} onClick={() => void run(refreshStatus)}>Cập nhật trạng thái</button>
          <Link to="/giao-dich">Lịch sử thanh toán</Link>
        </div>
      </>}
      {!marker && transaction?.status === "FAILED" && item.is_payable &&
        <button disabled={busy} onClick={() => setTransaction(null)}>Bắt đầu yêu cầu thanh toán mới</button>}
      {!marker && !item.is_payable && !transaction && <p>Kỳ này hiện không thể thanh toán. <Link to="/giao-dich">Xem lịch sử</Link></p>}
      {!marker && item.is_payable && !transaction && !ticket && <>
        <button className={challenge ? "" : "primary"} disabled={busy || resend > 0} onClick={requestCode}>
          {resend ? `Gửi lại sau ${resend}s` : challenge ? "Gửi lại mã thanh toán" : "Gửi mã thanh toán"}
        </button>
        {challenge && <form className="form-stack otp-form" onSubmit={event => {
          event.preventDefault();
          void run(async () => {
            const next = await api<Authorization>("/payment-otp-verifications", { token, method: "POST",
              body: { challenge_id: challenge.challenge_id, installment_id: id, otp } });
            setTicket(next); setOtp("");
          });
        }}>
          <label>Mã thanh toán<input className="otp-input" inputMode="numeric" autoComplete="one-time-code" value={otp}
            onChange={event => setOtp(event.target.value)} maxLength={6} pattern="[0-9]{6}" required /></label>
          <small>{expires ? `Mã còn hiệu lực khoảng ${expires} giây.` : "Mã đã hết hạn. Hãy gửi mã mới."}</small>
          <button className="primary" disabled={busy || !expires}>Xác minh mã</button>
        </form>}
      </>}
      {!marker && ticket && <div className="form-stack"><p className="notice success" role="status">
        {ticketExpires ? `Đã xác minh. Vé còn hiệu lực khoảng ${ticketExpires} giây.` : "Vé đã hết hạn."}</p>
        {ticketExpires ? <button className="primary" disabled={busy} onClick={pay}>Xác nhận trả {money(item.total_due)}</button>
          : <button disabled={busy} onClick={() => { setTicket(null); setChallenge(null); }}>Về bước gửi mã</button>}
      </div>}
    </section>
  </div>;
}
