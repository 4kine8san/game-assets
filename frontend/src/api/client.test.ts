import { AxiosError, type AxiosResponse } from "axios";
import { beforeEach, expect, it, vi } from "vitest";
import client from "./client";

beforeEach(() => void vi.spyOn(console, "error").mockImplementation(() => {}));

it.each([
  ["サーバーの説明", { status: 400, data: { detail: "不正な値です" } }, "不正な値です"],
  [
    "説明が文字列でない",
    { status: 422, data: { detail: [{ msg: "x" }] } },
    "通信エラーが発生しました (HTTP 422: GET /api/x)",
  ],
  ["応答がない", undefined, "サーバーに接続できません (GET /api/x)"],
])("%s場合のエラーメッセージ", async (_name, response, expected) => {
  const request = client.get("/api/x", {
    adapter: (config) =>
      Promise.reject(new AxiosError("失敗", "", config, null, response as AxiosResponse)),
  });
  await expect(request).rejects.toThrow(expected);
});
