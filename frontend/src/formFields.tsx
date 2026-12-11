import { useId, useLayoutEffect, useRef, useState, type InputHTMLAttributes } from "react";
import { groupVnd, vndDigits } from "./formats";

export function PasswordField({ minLength, autoComplete }: { minLength?: number; autoComplete: string }) {
  const [visible, setVisible] = useState(false);
  const id = useId();
  return <div className="password-field">
    <label htmlFor={id}>Mật khẩu</label>
    <div className="password-input">
      <input id={id} name="password" type={visible ? "text" : "password"} minLength={minLength}
        autoComplete={autoComplete} required />
      <button type="button" aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
        aria-controls={id} onClick={() => setVisible(value => !value)}>
        <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7">
          <path d="M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12Z" />
          <circle cx="12" cy="12" r="2.5" />
          {visible && <path d="M4 4l16 16" />}
        </svg>
      </button>
    </div>
  </div>;
}

type VndProps = Pick<InputHTMLAttributes<HTMLInputElement>, "name" | "disabled"> & {
  initial: string; label: string; changed?: (value: string) => void;
};

export function VndField({ name, disabled, initial, label, changed }: VndProps) {
  const [value, setValue] = useState(() => groupVnd(initial));
  const [pasteError, setPasteError] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const caret = useRef<number | null>(null);
  const help = useId();

  useLayoutEffect(() => {
    if (caret.current !== null) {
      input.current?.setSelectionRange(caret.current, caret.current);
      caret.current = null;
    }
  }, [value]);

  function apply(next: string, digitCount?: number) {
    setPasteError(false);
    if (digitCount !== undefined) {
      let pos = 0;
      let seen = 0;
      while (pos < next.length && seen < digitCount) {
        if (next[pos] !== ".") seen += 1;
        pos += 1;
      }
      if (next === value) input.current?.setSelectionRange(pos, pos);
      else caret.current = pos;
    }
    setValue(next);
    changed?.(next);
  }

  return <label>{label}<input ref={input} name={name} inputMode="numeric" value={value} required disabled={disabled}
    aria-describedby={pasteError ? help : undefined} aria-invalid={pasteError || undefined}
    onChange={event => {
      const next = event.target.value;
      const edit = event.nativeEvent as InputEvent;
      // Chỉ bỏ dấu nhóm còn lại do thao tác sửa một chữ số/xóa. Giữ input sai để báo lỗi.
      const editingFormatted = vndDigits(value) !== null && /^[0-9.]*$/.test(next)
        && ((edit.inputType === "insertText" && /^[0-9]$/.test(edit.data ?? "")) || edit.inputType?.startsWith("delete"));
      const digits = editingFormatted ? next.replaceAll(".", "") : vndDigits(next);
      if (digits === null) apply(next);
      else {
        const left = next.slice(0, event.target.selectionStart ?? next.length);
        apply(groupVnd(digits), left.replaceAll(".", "").length);
      }
    }}
    onKeyDown={event => {
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const field = event.currentTarget;
      const at = field.selectionStart ?? 0;
      if (at !== field.selectionEnd || vndDigits(value) === null) return;
      // Bỏ qua dấu nhóm khi xóa để backspace/delete vẫn xóa chữ số kề dấu.
      const remove = event.key === "Backspace" && value[at - 1] === "." ? at - 2
        : event.key === "Delete" && value[at] === "." ? at + 1 : -1;
      if (remove < 0) return;
      event.preventDefault();
      const before = value.slice(0, remove).replaceAll(".", "");
      const after = value.slice(remove + 1).replaceAll(".", "");
      apply(groupVnd(before + after), before.length);
    }}
    onPaste={event => {
      event.preventDefault();
      const pasted = event.clipboardData.getData("text");
      const digits = vndDigits(pasted);
      if (digits === null) {
        // Giữ chuỗi sai trong ô để submit không dùng nhầm số hợp lệ cũ.
        apply(pasted.replace(/[\r\n]/g, " "));
        setPasteError(true);
        return;
      }
      const start = event.currentTarget.selectionStart ?? 0;
      const end = event.currentTarget.selectionEnd ?? value.length;
      const before = value.slice(0, start);
      const after = value.slice(end);
      if (vndDigits(value) === null && (before || after)) {
        apply(before + pasted + after);
        return;
      }
      const left = before.replaceAll(".", "") + digits;
      apply(groupVnd(left + after.replaceAll(".", "")), left.length);
    }} />
    {pasteError && <small id={help} role="alert">Chỉ dán số nguyên VND hoặc nhóm nghìn hợp lệ.</small>}
  </label>;
}
