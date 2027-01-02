import { screen, waitFor } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import * as api from "../api/assets";
import { searchGameInfo } from "../api/search";
import { MESSAGES } from "../constants/messages";
import { ASSET, findField, photoInput, renderApp } from "../test/renderApp";

vi.mock("../api/masters", () => import("../test/mockMasters"));
vi.mock("../api/assets");
vi.mock("../api/search");

const VALID = { 資産名: " ゼルダ ", ハード: "switch", 状態: "used", 資産評価額: "8000" };

beforeEach(() => {
  vi.mocked(api.fetchAssets).mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    limit: 50,
    total_pages: 1,
  });
  vi.mocked(api.createAsset).mockResolvedValue(ASSET);
});

async function fill(user: UserEvent, values: Partial<typeof VALID>) {
  await screen.findByRole("option", { name: "Switch" });
  for (const [label, value] of Object.entries(values)) {
    const field = await findField(label);
    if (field instanceof HTMLSelectElement) await user.selectOptions(field, value);
    else await user.type(field, value);
  }
}
function omit(values: typeof VALID, key: string) {
  return Object.fromEntries(Object.entries(values).filter(([k]) => k !== key));
}

const submit = (user: UserEvent) => user.click(screen.getByRole("button", { name: "登録する" }));

it.each([
  ["資産名", MESSAGES.ERR_NAME_REQUIRED],
  ["ハード", MESSAGES.ERR_HARDWARE_REQUIRED],
  ["状態", MESSAGES.ERR_CONDITION_REQUIRED],
  ["資産評価額", MESSAGES.ERR_ASSET_VALUE_REQUIRED],
])("%sが未入力なら登録しない", async (missing, message) => {
  const user = renderApp("/register");
  await fill(user, omit(VALID, missing));
  await submit(user);
  expect(screen.getByText(message)).toBeTruthy();
  expect(api.createAsset).not.toHaveBeenCalled();
});

it.each([
  ["0", MESSAGES.ERR_ASSET_VALUE_INVALID],
  ["2000000001", MESSAGES.ERR_ASSET_VALUE_TOO_LARGE],
])("評価額が %s なら登録しない", async (value, message) => {
  const user = renderApp("/register");
  await fill(user, { ...VALID, 資産評価額: value });
  await submit(user);
  expect(screen.getByText(message)).toBeTruthy();
  expect(api.createAsset).not.toHaveBeenCalled();
});

it("入力内容と写真を送り、一覧へ戻る", async () => {
  const user = renderApp("/register");
  await fill(user, { ...VALID, 資産評価額: "8,000円" });
  await user.upload(photoInput(), new File(["x"], "a.jpg", { type: "image/jpeg" }));
  await submit(user);
  await waitFor(() => expect(window.location.pathname).toBe("/"));
  const sent = vi.mocked(api.createAsset).mock.calls[0][0];
  expect(sent.get("name")).toBe("ゼルダ");
  expect(sent.get("asset_value")).toBe("8000"); // 数字以外は入力できない
  expect(sent.get("ownership_status")).toBe("holding");
  expect(sent.has("maker")).toBe(false);
  expect(sent.getAll("photos")).toHaveLength(1);
});

it("登録に失敗したら、入力を残したまま知らせる", async () => {
  vi.mocked(api.createAsset).mockRejectedValue(new Error());
  const user = renderApp("/register");
  await fill(user, VALID);
  await submit(user);
  expect(await screen.findByText(MESSAGES.ERR_REGISTER_FAILED)).toBeTruthy();
  expect((await findField("資産名")).value).toBe(VALID.資産名);
});

it("登録に失敗した理由が分かれば、それを知らせる", async () => {
  vi.mocked(api.createAsset).mockRejectedValue(new Error("無効な画像ファイルです"));
  const user = renderApp("/register");
  await fill(user, VALID);
  await submit(user);
  expect(await screen.findByText("無効な画像ファイルです")).toBeTruthy();
});

it("自動入力は、見つかった項目だけを上書きする", async () => {
  vi.mocked(searchGameInfo).mockResolvedValue({
    found: true,
    source_title: "Zelda",
    maker: null,
    genre: null,
    release_year: "1986",
    official_url: null,
    price_used: 3000,
    price_new: null,
  });
  const user = renderApp("/register");
  await fill(user, VALID);
  await user.type(await findField("ゲームメーカー"), "任天堂");
  await user.click(screen.getByRole("button", { name: /情報を自動入力/ }));
  expect(await screen.findByText("「Zelda」の情報を入力しました（中古: ¥3,000）")).toBeTruthy();
  expect((await findField("販売年")).value).toBe("1986");
  expect((await findField("ゲームメーカー")).value).toBe("任天堂");
});
