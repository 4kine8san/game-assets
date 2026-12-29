import { expect, it, vi } from "vitest";
import { applyRotation } from "../components/photoUtils";
import {
  OWNERSHIP_STATUS_COLOR,
  OWNERSHIP_STATUS_LABEL,
  OWNERSHIP_STATUS_OPTIONS,
} from "../constants/labels";
import { getApiErrorDetail } from "./apiError";
import { formatPriceInfo } from "./formatPrice";

it.each([
  [null, null, ""],
  [3000, null, "（中古: ¥3,000）"],
  [null, 6000, "（未使用: ¥6,000）"],
  [3000, 6000, "（中古: ¥3,000 / 未使用: ¥6,000）"],
])("価格の表示: 中古 %s、未使用 %s", (used, unused, expected) => {
  expect(formatPriceInfo(used, unused)).toBe(expected);
});

it.each([
  [{ response: { data: { detail: "詳細" } } }, "詳細"],
  [new Error("メッセージ"), "メッセージ"],
  ["文字列", undefined],
  [undefined, undefined],
])("エラーの説明を取り出す: %o", (error, expected) => {
  expect(getApiErrorDetail(error)).toBe(expected);
});

it("保有状況の選択肢には、表示名と色がすべてある", () => {
  const labels = Object.fromEntries(OWNERSHIP_STATUS_OPTIONS.map((o) => [o.value, o.label]));
  expect(OWNERSHIP_STATUS_LABEL).toEqual(labels);
  expect(Object.keys(OWNERSHIP_STATUS_COLOR)).toEqual(Object.keys(labels));
});

it("回転しない写真は元のファイルのまま送る", async () => {
  const file = new File(["x"], "a.png");
  expect(await applyRotation(file, 0)).toBe(file);
});

it.each([
  [90, [300, 400]],
  [180, [400, 300]],
  [270, [300, 400]],
])("横 400 × 縦 300 の写真を %i° 回すと %o になる", async (rotation, expected) => {
  vi.stubGlobal(
    "Image",
    class {
      width = 400;
      height = 300;
      onload?: () => void;
      set src(_url: string) {
        queueMicrotask(() => this.onload?.());
      }
    },
  );
  let size: number[] = [];
  const context = { translate() {}, rotate() {}, drawImage() {} };
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(context as never);
  vi.spyOn(HTMLCanvasElement.prototype, "toBlob").mockImplementation(function (
    this: HTMLCanvasElement,
    callback,
  ) {
    size = [this.width, this.height];
    callback(new Blob(["y"]));
  });
  const rotated = await applyRotation(new File(["x"], "a.png"), rotation);
  expect(size).toEqual(expected);
  expect(rotated.type).toBe("image/jpeg");
  vi.unstubAllGlobals();
});
