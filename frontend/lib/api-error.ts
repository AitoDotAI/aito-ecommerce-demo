/** The message of an error answer. Most endpoints answer `{"error": "…"}`; the KPI API (ADR 0065) answers `{"error": {"code", "message"}}`,
 *  which was shown as "[object Object]". An error object without a message is shown as its JSON rather than dropped. */
export function serverErrorMessage(body: unknown): string | null {
  const error = (body as { error?: unknown } | null)?.error;
  if (error == null) return null;
  if (typeof error === "string") return error;
  const message = (error as { message?: unknown }).message;
  return typeof message === "string" ? message : JSON.stringify(error);
}
