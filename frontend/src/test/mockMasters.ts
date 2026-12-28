import type { MasterItem } from "../api/masters";

const MASTERS: Record<string, MasterItem[]> = {
  category: [{ value: "consumer", label: "コンシューマ" }],
  hardware: [{ value: "switch", label: "Switch" }],
  condition: [{ value: "used", label: "中古" }],
};

export const fetchMasters = async (type: string) => MASTERS[type] ?? [];
