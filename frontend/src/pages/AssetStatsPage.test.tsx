import { screen } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { fetchStats } from "../api/stats";
import { MESSAGES } from "../constants/messages";
import { renderApp } from "../test/renderApp";

vi.mock("../api/masters", () => import("../test/mockMasters"));
vi.mock("../api/stats");

const stats = (y_label: string, ...values: number[]) => ({
  x_label: "ハード",
  y_label,
  items: values.map((value, i) => ({ label: `機種${i}`, value })),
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

it("取得に失敗したら知らせる", async () => {
  vi.mocked(fetchStats).mockRejectedValueOnce(new Error());
  await openAndSelect("total_value");
  expect(await screen.findByText(MESSAGES.ERR_FETCH_FAILED)).toBeTruthy();
});

it.fails("GA-B7: 平均評価額では、平均どうしの合計を表示しない", async () => {
  vi.mocked(fetchStats).mockResolvedValueOnce(stats("平均評価額", 8000, 500));
  await openAndSelect("avg_value");
  await screen.findByText("¥8,000");
  expect(screen.queryByText("¥8,500")).toBeNull();
});

it.fails("GA-B12: 切り替えに失敗したとき、前の件数に円を付けて表示しない", async () => {
  vi.mocked(fetchStats).mockRejectedValueOnce(new Error());
  await openAndSelect("total_value");
  await screen.findByText(MESSAGES.ERR_FETCH_FAILED);
  expect(screen.queryByText("¥12")).toBeNull();
});
