import { CheckCircle2, ChevronDown, ChevronUp, ClipboardList, XCircle } from "lucide-react";
import { useState } from "react";
import type { ToolTraceItem } from "../types/api";

const TOOL_LABELS: Record<string, string> = {
  search_restaurants: "Searched restaurants",
  get_menu: "Checked menu",
  add_to_cart: "Added to cart",
  view_cart: "Checked cart",
  preview_order: "Prepared order summary",
  place_order: "Placed order",
  track_order: "Checked order status",
  cancel_order: "Cancelled order",
};

export function ToolTraceList({ traces }: { traces: ToolTraceItem[] }) {
  const [expanded, setExpanded] = useState(false);
  if (!traces || traces.length === 0) return null;

  return (
    <div className="mt-2.5 rounded-xl border border-stone-200 bg-stone-50/80 p-2.5 text-xs">
      <button
        type="button"
        onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center justify-between text-left font-medium text-stone-700"
      >
        <span className="flex items-center gap-1.5">
          <ClipboardList className="h-3.5 w-3.5 text-[#FC8019]" />
          Order Steps ({traces.length})
        </span>
        {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
      </button>

      <div className="mt-2 flex flex-wrap gap-1.5">
        {traces.map((t, idx) => (
          <span
            key={`${t.tool_name}-${idx}`}
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 font-medium ${
              t.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-700"
            }`}
          >
            {t.ok ? <CheckCircle2 className="h-3 w-3" /> : <XCircle className="h-3 w-3" />}
            {TOOL_LABELS[t.tool_name] || t.tool_name} ({t.duration_ms}ms)
          </span>
        ))}
      </div>

      {expanded && (
        <div className="mt-2.5 space-y-2 border-t border-stone-200 pt-2">
          {traces.map((t, idx) => (
            <div key={`detail-${idx}`} className="rounded-lg bg-white p-2 ring-1 ring-stone-200">
              <div className="flex items-center justify-between font-mono text-[11px] font-semibold text-stone-800">
                <span>{t.tool_name}</span>
                <span className={t.ok ? "text-emerald-600" : "text-red-600"}>
                  {t.ok ? "OK" : "ERROR"}
                </span>
              </div>
              <div className="mt-1 font-mono text-[11px] text-stone-500">
                Args: {JSON.stringify(t.arguments)}
              </div>
              {t.error ? (
                <div className="mt-1 text-[11px] text-red-600">{t.error}</div>
              ) : (
                <pre className="mt-1 max-h-32 overflow-auto rounded bg-stone-50 p-1.5 font-mono text-[10px] text-stone-700">
                  {JSON.stringify(t.result, null, 2)}
                </pre>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
