import { screen, waitFor } from "@testing-library/react";
import type { UserEvent } from "@testing-library/user-event";
import { beforeEach, expect, it, vi } from "vitest";
import * as api from "../api/assets";
import { MESSAGES } from "../constants/messages";
import { ASSET, findField, photoInput, renderApp } from "../test/renderApp";

vi.mock("../api/masters", () => import("../test/mockMasters"));
vi.mock("../api/assets");

const NEW_PHOTO = new File(["x"], "new.jpg", { type: "image/jpeg" });

beforeEach(() => {
  vi.stubGlobal("confirm", () => true);
  vi.mocked(api.fetchAssets).mockResolvedValue({
    items: [],
    total: 0,
    page: 1,
    limit: 50,
    total_pages: 1,
  });
  vi.mocked(api.fetchAsset).mockImplementation(async (id) => ({ ...ASSET, id }));
  // サーバーと同じく、削除した写真は返さない
  vi.mocked(api.addPhotos).mockImplementation(async () => {
    const deleted = vi.mocked(api.deletePhoto).mock.calls.map(([, photoId]) => photoId);
    const photos = [...ASSET.photos, { ...ASSET.photos[0], id: 12 }];
    return { ...ASSET, photos: photos.filter((p) => !deleted.includes(p.id)) };
  });
});

async function openEditPage() {
  const user = renderApp("/assets/1/edit");
  await screen.findByText("a.jpg");
  await screen.findByRole("option", { name: "Switch" });
  return user;
}
const save = (user: UserEvent) => user.click(screen.getByRole("button", { name: "保存する" }));

it("資産名を空にすると保存しない", async () => {
  const user = await openEditPage();
  await user.clear(await findField("資産名"));
  await save(user);
  expect(screen.getByText(MESSAGES.ERR_NAME_REQUIRED)).toBeTruthy();
  expect(api.updateAsset).not.toHaveBeenCalled();
});

it("評価額が上限を超えていると保存しない", async () => {
  const user = await openEditPage();
  const field = await findField("資産評価額");
  await user.clear(field);
  await user.type(field, "2000000001");
  await save(user);
  expect(screen.getByText(MESSAGES.ERR_ASSET_VALUE_TOO_LARGE)).toBeTruthy();
  expect(api.updateAsset).not.toHaveBeenCalled();
});

it("写真の削除・回転・追加と、最終的な並び順を送る", async () => {
  const user = await openEditPage();
  await user.click(screen.getAllByTitle("削除")[0]);
  await user.click(screen.getByTitle("左90°"));
  await user.upload(photoInput(), NEW_PHOTO);
  await save(user);
  await waitFor(() => expect(window.location.pathname).toBe("/"));
  expect(api.updateAsset).toHaveBeenCalledWith(
    1,
    expect.objectContaining({ name: ASSET.name, asset_value: 8000, maker: null }),
  );
  expect(api.deletePhoto).toHaveBeenCalledExactlyOnceWith(1, 10);
  expect(api.rotatePhoto).toHaveBeenCalledExactlyOnceWith(1, 11, 270);
  expect(api.reorderPhotos).toHaveBeenCalledWith(1, [11, 12]);
});

it("写真を入れ替えた順に送る", async () => {
  const user = await openEditPage();
  await user.click(screen.getAllByTitle("下へ")[0]);
  await save(user);
  await waitFor(() => expect(api.reorderPhotos).toHaveBeenCalledWith(1, [11, 10]));
});

it("管理者でなければ保存できない", async () => {
  renderApp("/assets/1/edit", { isAdmin: false });
  await screen.findByText("閲覧モード");
  expect(screen.queryByRole("button", { name: "保存する" })).toBeNull();
});

it.each(["rotatePhoto", "addPhotos", "reorderPhotos"] as const)(
  "%s で失敗した保存をやり直しても、済んだ処理は繰り返さない",
  async (failing) => {
    vi.mocked(api[failing]).mockRejectedValueOnce(new Error());
    const user = await openEditPage();
    await user.click(screen.getAllByTitle("削除")[0]);
    await user.click(screen.getByTitle("左90°"));
    await user.upload(photoInput(), NEW_PHOTO);
    await save(user);
    await screen.findByText(MESSAGES.ERR_SAVE_FAILED);
    await save(user);
    await waitFor(() => expect(window.location.pathname).toBe("/"));

    const calls = (name: "rotatePhoto" | "addPhotos") => (name === failing ? 2 : 1);
    expect(api.deletePhoto).toHaveBeenCalledTimes(1);
    expect(api.rotatePhoto).toHaveBeenCalledTimes(calls("rotatePhoto"));
    expect(api.addPhotos).toHaveBeenCalledTimes(calls("addPhotos"));
    expect(api.reorderPhotos).toHaveBeenLastCalledWith(1, [11, 12]);
  },
);

it("保存に失敗した理由が分かれば、それを知らせる", async () => {
  vi.mocked(api.updateAsset).mockRejectedValueOnce(new Error("無効な画像ファイルです"));
  const user = await openEditPage();
  await save(user);
  expect(await screen.findByText("無効な画像ファイルです")).toBeTruthy();
});

it("サーバーの上限より長い文字は入力できない", async () => {
  await openEditPage();
  const limits = { 資産名: 255, メーカー: 255, 公式サイト: 500, タグ: 500, 説明: 5000 };
  for (const [label, limit] of Object.entries(limits)) {
    expect((await findField(label)).getAttribute("maxlength"), label).toBe(String(limit));
  }
});

it("読み込みに失敗したら、保存も削除もできない", async () => {
  vi.mocked(api.fetchAsset).mockRejectedValue(new Error());
  const user = renderApp("/assets/1/edit");
  await screen.findByText(MESSAGES.ERR_LOAD_FAILED);
  expect(screen.queryByRole("button", { name: /保存する|削除する|コピーを作成/ })).toBeNull();
  await user.click(screen.getByRole("button", { name: /一覧に戻る/ }));
  expect(window.location.pathname).toBe("/");
});

it("コピーした資産の編集画面に、前の未保存の写真を持ち越さない", async () => {
  vi.mocked(api.copyAsset).mockResolvedValue({ ...ASSET, id: 2 });
  const user = await openEditPage();
  await user.upload(photoInput(), NEW_PHOTO);
  await user.click(screen.getByRole("button", { name: /コピーを作成/ }));
  await waitFor(() => expect(api.fetchAsset).toHaveBeenCalledWith(2));
  await screen.findByText("a.jpg");
  expect(screen.queryByText("new.jpg")).toBeNull();
});
