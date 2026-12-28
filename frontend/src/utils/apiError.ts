export function getApiErrorDetail(err: unknown): string | undefined {
  // axios 生エラー (response 付き) の場合は detail を直接返す
  const detail = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail;
  if (detail) return detail;
  // client.ts のインターセプタは Error(メッセージ組み立て済み) に変換して reject するため、
  // その場合は message を返す
  if (err instanceof Error && err.message) return err.message;
  return undefined;
}
