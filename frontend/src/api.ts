export class ApiError extends Error {
  constructor(message: string, public status: number, public code = "", public requestId = "") {
    super(message);
  }
}

type Options = {
  token?: string; method?: "GET" | "POST" | "PATCH"; body?: unknown;
  key?: string; signal?: AbortSignal;
};

// Một biên HTTP cho cả ba service. URL luôn đi qua Gateway của trang hiện tại.
export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const headers = new Headers();
  if (options.token) headers.set("Authorization", "Bearer " + options.token);
  if (options.key) headers.set("Idempotency-Key", options.key);
  let body: string | URLSearchParams | undefined;
  if (options.body instanceof URLSearchParams) body = options.body;
  else if (options.body !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(options.body);
  }

  let response: Response;
  const timeout = AbortSignal.timeout(28_000);
  const signal = options.signal ? AbortSignal.any([timeout, options.signal]) : timeout;
  try {
    response = await fetch("/api/v1" + path, { method: options.method ?? "GET", headers, body, signal, cache: "no-store" });
  } catch {
    throw new ApiError("Không nhận được phản hồi. Kiểm tra kết nối rồi thử lại.", 0);
  }
  if (response.status === 401 && options.token) {
    window.dispatchEvent(new CustomEvent("f168:unauthorized", { detail: options.token }));
  }
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const issue = data?.error;
    const fallback = response.status >= 500 ? "Dịch vụ tạm thời không khả dụng." : "Không đọc được kết quả từ máy chủ.";
    const message = issue?.code === "SERVICE_UNAVAILABLE" ? fallback : issue?.message;
    throw new ApiError(message || fallback, response.status, issue?.code, issue?.request_id || response.headers.get("X-Request-ID") || "");
  }
  return data as T;
}
