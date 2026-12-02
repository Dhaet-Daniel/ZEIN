export const API_BASE =
  ((import.meta as any).env?.VITE_API_BASE as string) || "http://localhost:8000/api/v1";

export class ApiError extends Error {
  status: number;
  code?: string;
  details?: any;
  payload: any;

  constructor(status: number, payload: any) {
    const parsed = parseError(payload);
    super(parsed.message || `Request failed (${status})`);
    this.name = "ApiError";
    this.status = status;
    this.code = parsed.code;
    this.details = parsed.details;
    this.payload = payload;
  }

  get detail(): any {
    return this.details ?? this.payload;
  }
}

function extractMessage(detail: any): string {
  if (!detail) return "";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((item) => item?.msg || JSON.stringify(item)).join(", ");
  if (typeof detail === "object") {
    if (typeof detail.message === "string") return detail.message;
    if (detail.detail) return extractMessage(detail.detail);
  }
  return JSON.stringify(detail);
}

function parseError(payload: any): { message: string; code?: string; details?: any } {
  const body = payload?.error ?? payload;
  if (body && typeof body === "object" && !Array.isArray(body)) {
    const details = body.details ?? body.detail;
    const message =
      typeof body.message === "string" && body.message
        ? body.message
        : extractMessage(details ?? body);
    return {
      message,
      code: typeof body.code === "string" ? body.code : undefined,
      details,
    };
  }
  return { message: extractMessage(body) };
}

type Options = {
  method?: string;
  token?: string | null;
  body?: unknown;
  form?: FormData;
};

export async function api<T = any>(path: string, options: Options = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.token) headers.Authorization = `Bearer ${options.token}`;

  let body: BodyInit | undefined;
  if (options.form) {
    body = options.form;
  } else if (options.body !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.body);
  }

  const response = await fetch(`${API_BASE}${path}`, {
    method: options.method || "GET",
    headers,
    body,
  });

  if (!response.ok) {
    let detail: any = null;
    try {
      detail = await response.json();
    } catch {
      detail = response.statusText;
    }
    throw new ApiError(response.status, detail);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
