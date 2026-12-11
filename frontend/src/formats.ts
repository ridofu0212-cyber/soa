export const LOAN_TERMS = [3, 6, 12] as const;

export function groupVnd(digits: string) {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
}

export function vndDigits(input: string): string | null {
  if (input.trim() !== input) return null;
  if (/^[0-9]+$/.test(input)) return input;
  if (/^[0-9]{1,3}(\.[0-9]{3})+$/.test(input)) return input.replaceAll(".", "");
  return null;
}

export function parseVnd(input: string): number {
  const digits = vndDigits(input);
  const value = digits === null ? NaN : Number(digits);
  if (!Number.isSafeInteger(value) || value <= 0) {
    throw new Error("Nhập số tiền VND nguyên dương, ví dụ 5000000 hoặc 5.000.000, trong phạm vi số nguyên an toàn.");
  }
  return value;
}

// Dời dấu thập phân bằng chuỗi. NUMERIC(10,6) cho tối đa 4 chữ số phần nguyên của tỷ lệ.
export function percentToRate(input: string): string {
  if (input.trim() !== input || !/^[0-9]+([.,][0-9]{1,4})?$/.test(input)) {
    throw new Error("Nhập phần trăm không âm, tối đa 4 chữ số thập phân, dùng một dấu phẩy hoặc dấu chấm.");
  }
  const [whole, fraction = ""] = input.replace(",", ".").split(".");
  const digits = whole.replace(/^0+(?=[0-9])/, "").padStart(2, "0");
  if (digits.length > 6) throw new Error("Lãi suất năm phải nhỏ hơn 1.000.000%.");
  const tail = (digits.slice(-2) + fraction).replace(/0+$/, "");
  return (digits.slice(0, -2) || "0") + (tail ? "." + tail : "");
}

export function rateToPercent(input: string): string {
  // Decimal rất nhỏ đôi khi được Pydantic biểu diễn ở dạng 0.000001 hoặc 1E-6.
  const parts = /^([0-9]+)(?:\.([0-9]+))?(?:e([+-]?[0-9]+))?$/i.exec(input);
  if (!parts) return "";
  const [, whole, fraction = "", exponent = "0"] = parts;
  const shift = Number(exponent);
  if (!Number.isInteger(shift) || Math.abs(shift) > 10) return "";
  const digits = whole + fraction;
  const cut = whole.length + shift + 2;
  const percentWhole = (cut <= 0 ? "0" : digits.slice(0, cut).padEnd(cut, "0")).replace(/^0+(?=[0-9])/, "");
  const percentTail = (cut < 0 ? "0".repeat(-cut) + digits : digits.slice(cut)).replace(/0+$/, "");
  return percentWhole + (percentTail ? "," + percentTail : "");
}

export function day(iso: string | null | undefined): string {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "—";
  const date = new Date(iso + "T00:00:00Z");
  if (Number.isNaN(date.getTime()) || date.toISOString().slice(0, 10) !== iso) return "—";
  return iso.split("-").reverse().join("/");
}

const vnTime = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Ho_Chi_Minh", hourCycle: "h23", numberingSystem: "latn",
  day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", second: "2-digit",
});

export function stamp(iso: string | null | undefined): string {
  if (!iso || day(iso.slice(0, 10)) === "—"
      || !/^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/.test(iso)) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "—";
  const parts = Object.fromEntries(vnTime.formatToParts(date).map(({ type, value }) => [type, value]));
  return `${parts.day}/${parts.month}/${parts.year} ${parts.hour}:${parts.minute}:${parts.second}`;
}

export function customerCode(uuid: string): string {
  return "KH-" + uuid.slice(0, 8).toUpperCase();
}
