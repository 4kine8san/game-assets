import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "../App";
import type { Asset } from "../types/asset";

export const ASSET = {
  id: 1,
  name: "ゼルダの伝説",
  asset_category: "consumer",
  hardware: "switch",
  condition: "used",
  ownership_status: "holding",
  asset_value: 8000,
  photos: [
    { id: 10, file_name: "a.jpg", url: "/a", sort_order: 0 },
    { id: 11, file_name: "b.jpg", url: "/b", sort_order: 1 },
  ],
} as unknown as Asset;

/** アプリ全体を開く(既定は管理者)。API は各テストで vi.mock しておく */
export function renderApp(path: string, { isAdmin = true } = {}) {
  sessionStorage.setItem("adminMode", String(isAdmin));
  window.history.pushState({}, "", path);
  render(<App />);
  return userEvent.setup();
}

/** 見出し(label)の下にある入力欄。label と入力欄が結び付いていないため、位置で探す */
export async function findField(label: string) {
  const heading = await screen.findByText(label, { selector: "label", exact: false });
  return heading.parentElement!.querySelector<HTMLInputElement | HTMLSelectElement>(
    "input, select, textarea",
  )!;
}

export const photoInput = () => document.querySelector<HTMLInputElement>('input[type="file"]')!;
