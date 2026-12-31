import { screen, waitFor } from "@testing-library/react";
import { beforeEach, expect, it, vi } from "vitest";
import { fetchAssets } from "../api/assets";
import { MESSAGES } from "../constants/messages";
import { ASSET, renderApp } from "../test/renderApp";

vi.mock("../api/masters", () => import("../test/mockMasters"));
vi.mock("../api/assets");

const RESULT = { items: [ASSET], total: 1, page: 1, limit: 50, total_pages: 1 };

beforeEach(() => {
  sessionStorage.clear();
  vi.mocked(fetchAssets).mockReset();
});

it("最初の取得に失敗したら、読み込み中の表示を消して知らせる", async () => {
  vi.mocked(fetchAssets).mockRejectedValue(new Error());
  renderApp("/");
  expect(await screen.findByText(MESSAGES.ERR_FETCH_FAILED)).toBeTruthy();
  await waitFor(() => expect(screen.queryByText("読み込み中...")).toBeNull());
});

it("条件を変えた後の取得に失敗したら、前の条件の結果を残さない", async () => {
  vi.mocked(fetchAssets).mockResolvedValueOnce(RESULT).mockRejectedValueOnce(new Error());
  const user = renderApp("/");
  await screen.findByText(ASSET.name);
  expect(screen.getByText("全 1 件")).toBeTruthy();

  await user.selectOptions(await screen.findByDisplayValue(/ハード/), "switch");

  expect(await screen.findByText(MESSAGES.ERR_FETCH_FAILED)).toBeTruthy();
  await waitFor(() => expect(screen.queryByText("読み込み中...")).toBeNull());
  expect(screen.queryByText(ASSET.name)).toBeNull();
  expect(screen.queryByText("全 1 件")).toBeNull();

  vi.mocked(fetchAssets).mockResolvedValueOnce(RESULT);
  await user.selectOptions(screen.getByDisplayValue("Switch"), "");
  expect(await screen.findByText("全 1 件")).toBeTruthy();
  expect(screen.queryByText(MESSAGES.ERR_FETCH_FAILED)).toBeNull();
});
