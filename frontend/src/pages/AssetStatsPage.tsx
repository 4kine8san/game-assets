import { useState, useEffect, useCallback, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from "recharts";
import { fetchStats } from "../api/stats";
import type { StatsResponse } from "../api/stats";
import { MESSAGES } from "../constants/messages";
import {
  CATEGORY_LABEL,
  OWNERSHIP_STATUS_LABEL,
  STATS_X_OPTIONS as X_OPTIONS,
  STATS_Y_OPTIONS as Y_OPTIONS,
} from "../constants/labels";
import { useMasters } from "../contexts/MastersContext";

const BAR_COLORS = [
  "#16a34a",
  "#22c55e",
  "#4ade80",
  "#86efac",
  "#0d9488",
  "#0891b2",
  "#2563eb",
  "#7c3aed",
  "#db2777",
  "#ea580c",
];

/** 集計結果。軸を切り替えても前の結果の表示名や単位が変わらないよう、取得時の軸と一緒に持つ。 */
interface LoadedStats extends StatsResponse {
  xAxis: string;
  yAxis: string;
}

/** 集計のコード値を表示名にする。販売年のように表示名が無いものは、そのまま返す。 */
function toAxisLabel(xAxis: string, code: string, masters: ReturnType<typeof useMasters>): string {
  switch (xAxis) {
    case "asset_category":
      return CATEGORY_LABEL[code] ?? code;
    case "ownership_status":
      return OWNERSHIP_STATUS_LABEL[code] ?? code;
    case "hardware":
    case "genre":
    case "edition":
      return masters[xAxis].find((m) => m.value === code)?.label ?? code;
    default:
      return code;
  }
}

export default function AssetStatsPage() {
  const navigate = useNavigate();
  const masters = useMasters();
  const [xAxis, setXAxis] = useState("hardware");
  const [yAxis, setYAxis] = useState("count");
  const [result, setResult] = useState<LoadedStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const loadSeqRef = useRef(0); // 古いレスポンスが後着して新しい結果を上書きするのを防ぐ

  const load = useCallback(async (x: string, y: string) => {
    const seq = ++loadSeqRef.current;
    setLoading(true);
    setError("");
    try {
      const stats = await fetchStats(x, y);
      if (seq !== loadSeqRef.current) return; // より新しいリクエストが発行済み
      setResult({ ...stats, xAxis: x, yAxis: y });
    } catch {
      if (seq !== loadSeqRef.current) return;
      setResult(null);
      setError(MESSAGES.ERR_FETCH_FAILED);
    } finally {
      if (seq === loadSeqRef.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load(xAxis, yAxis);
  }, [xAxis, yAxis, load]);

  const isYen = result?.yAxis !== "count";
  const hasTotal = result?.yAxis !== "avg_value"; // 平均どうしを足しても意味がない
  const items =
    result?.items.map((i) => ({ ...i, label: toAxisLabel(result.xAxis, i.code, masters) })) ?? [];
  const total = items.reduce((s, i) => s + i.value, 0);

  return (
    <div className="max-w-[960px] mx-auto px-6 py-7 min-h-screen">
      <div className="flex items-center gap-3.5 mb-5">
        <button
          className="py-2.5 px-4 text-[15px] border border-slate-200 rounded-lg bg-white cursor-pointer text-slate-600 whitespace-nowrap"
          onClick={() => navigate("/")}
        >
          ← 一覧に戻る
        </button>
        <h1 className="m-0 text-2xl font-extrabold text-slate-900">集計</h1>
      </div>

      <div className="flex gap-4 flex-wrap items-end bg-white border border-slate-200 rounded-xl p-[18px_20px] mb-5">
        <div className="flex flex-col gap-1.5">
          <label className="text-[13px] font-bold text-slate-700">X軸（分類）</label>
          <select
            className="py-2.5 px-3.5 text-[15px] border border-slate-300 rounded-lg bg-white min-w-[180px]"
            value={xAxis}
            onChange={(e) => setXAxis(e.target.value)}
          >
            {X_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <label className="text-[13px] font-bold text-slate-700">Y軸（値）</label>
          <select
            className="py-2.5 px-3.5 text-[15px] border border-slate-300 rounded-lg bg-white min-w-[180px]"
            value={yAxis}
            onChange={(e) => setYAxis(e.target.value)}
          >
            {Y_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        {result && (
          <div className="ml-auto text-[15px] text-slate-600 self-center">
            {hasTotal && (
              <>
                合計: <strong>{isYen ? `¥${total.toLocaleString()}` : `${total}件`}</strong>/{" "}
              </>
            )}
            {items.length} カテゴリ
          </div>
        )}
      </div>

      <div className="bg-white border border-slate-200 rounded-[14px] p-6 px-5 mb-5 min-h-[200px]">
        {loading ? (
          <div className="text-center p-[60px] text-base text-slate-500">読み込み中...</div>
        ) : error ? (
          <div className="text-center p-[60px] text-[15px] text-red-600">{error}</div>
        ) : !result || items.length === 0 ? (
          <div className="text-center p-[60px] text-base text-slate-500">データがありません</div>
        ) : (
          <>
            <div className="text-base font-bold text-slate-800 mb-4 text-center">
              {result.x_label}別 {result.y_label}
            </div>
            <ResponsiveContainer width="100%" height={360}>
              <BarChart data={items} margin={{ top: 10, right: 20, left: 10, bottom: 60 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#d1fae5" />
                <XAxis
                  dataKey="label"
                  tick={{ fontSize: 13, fill: "#374151" }}
                  angle={-35}
                  textAnchor="end"
                  interval={0}
                />
                <YAxis
                  tick={{ fontSize: 13, fill: "#374151" }}
                  tickFormatter={isYen ? (v: number) => `¥${v.toLocaleString()}` : undefined}
                />
                <Tooltip
                  formatter={(v) => {
                    const n = typeof v === "number" ? v : 0;
                    return isYen ? `¥${n.toLocaleString()}` : `${n}件`;
                  }}
                  contentStyle={{ borderRadius: "8px", border: "1px solid #bbf7d0" }}
                />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {items.map((item, i) => (
                    <Cell key={item.code} fill={BAR_COLORS[i % BAR_COLORS.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </>
        )}
      </div>

      {result && items.length > 0 && (
        <div className="bg-white border border-slate-200 rounded-[14px] overflow-hidden mb-10">
          <table className="w-full border-collapse">
            <thead>
              <tr>
                <th className="py-3 px-[18px] text-[13px] font-bold text-slate-600 bg-slate-50 border-b-2 border-slate-200 text-left">
                  {result.x_label}
                </th>
                <th className="py-3 px-[18px] text-[13px] font-bold text-slate-600 bg-slate-50 border-b-2 border-slate-200 text-right">
                  {result.y_label}
                </th>
              </tr>
            </thead>
            <tbody>
              {items.map((item, i) => (
                <tr key={item.code} className={i % 2 === 0 ? "bg-[#fafafa]" : ""}>
                  <td className="py-[11px] px-[18px] text-[15px] text-slate-800 border-b border-slate-100">
                    {item.label}
                  </td>
                  <td className="py-[11px] px-[18px] text-[15px] text-slate-800 border-b border-slate-100 text-right font-bold">
                    {isYen ? `¥${item.value.toLocaleString()}` : `${item.value}件`}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
