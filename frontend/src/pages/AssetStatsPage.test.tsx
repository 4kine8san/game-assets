import { act, screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { fetchStats } from "../api/stats";
import { MESSAGES } from "../constants/messages";
import { renderApp } from "../test/renderApp";

vi.mock("../api/masters", () => import("../test/mockMasters"));
vi.mock("../api/stats");

const stats = (y_label: string, ...values: number[]) => ({
  x_label: "ハード",
  y_label,
  items: values.map((value, i) => ({ code: `機種${i}`, value })),
});

beforeEach(() => {
  vi.mocked(fetchStats).mockResolvedValueOnce(stats("資産数", 12, 3));
});

/** 資産数の集計を開いてから、Y軸を切り替える */
async function openAndSelect(yAxis: string) {
  const user = renderApp("/stats");
  await screen.findByText("12件");
  await user.selectOptions(screen.getAllByRole("combobox")[1], yAxis);
}

it("資産数は件数で、合計評価額は円で表示する", async () => {
  vi.mocked(fetchStats).mockResolvedValueOnce(stats("合計評価額", 8000, 500));
  await openAndSelect("total_value");
  expect(await screen.findByText("¥8,000")).toBeTruthy();
  expect(screen.getByText("¥8,500")).toBeTruthy(); // 合計
  expect(fetchStats).toHaveBeenLastCalledWith("hardware", "total_value");
});

it.each([
  ["hardware", "switch", "Switch"],
  ["asset_category", "consumer", "コンシューマ"],
  ["ownership_status", "holding", "保有中"],
  ["release_year", "1998", "1998"],
  ["genre", "unknown", "unknown"], // マスタに無いもの
])("%s の %s は「%s」と表示する", async (xAxis, code, label) => {
  vi.mocked(fetchStats).mockReset();
  vi.mocked(fetchStats).mockResolvedValue({ ...stats("資産数"), items: [{ code, value: 7 }] });
  const user = renderApp("/stats");
  await screen.findByRole("cell", { name: "7件" });
  await user.selectOptions(screen.getAllByRole("combobox")[0], xAxis);
  expect(await screen.findByRole("cell", { name: label })).toBeTruthy();
});

it("取得に失敗したら知らせる", async () => {
  vi.mocked(fetchStats).mockRejectedValueOnce(new Error());
  await openAndSelect("total_value");
  expect(await screen.findByText(MESSAGES.ERR_FETCH_FAILED)).toBeTruthy();
});

it("平均評価額では、平均どうしの合計を表示しない", async () => {
  vi.mocked(fetchStats).mockResolvedValueOnce(stats("平均評価額", 8000, 500));
  await openAndSelect("avg_value");
  await screen.findByText("¥8,000");
  expect(screen.queryByText("¥8,500")).toBeNull();
  expect(screen.queryByText(/合計:/)).toBeNull();
  expect(screen.getByText("2 カテゴリ")).toBeTruthy();
});

it("切り替えに失敗したとき、前の件数に円を付けて表示しない", async () => {
  vi.mocked(fetchStats).mockRejectedValueOnce(new Error());
  await openAndSelect("total_value");
  await screen.findByText(MESSAGES.ERR_FETCH_FAILED);
  expect(screen.queryByText("¥12")).toBeNull();
});

it("続けて切り替えたとき、遅れて届いた前の結果で上書きしない", async () => {
  let respondLate: (result: ReturnType<typeof stats>) => void = () => {};
  vi.mocked(fetchStats)
    .mockReturnValueOnce(new Promise((resolve) => (respondLate = resolve)))
    .mockResolvedValueOnce(stats("平均評価額", 700));
  const user = renderApp("/stats");
  await screen.findByText("12件");
  const yAxis = screen.getAllByRole("combobox")[1];
  await user.selectOptions(yAxis, "total_value");
  await user.selectOptions(yAxis, "avg_value");
  await screen.findByText("¥700");
  await act(async () => respondLate(stats("合計評価額", 8000)));
  expect(screen.getByText("¥700")).toBeTruthy();
  expect(screen.queryByText("¥8,000")).toBeNull();
});
