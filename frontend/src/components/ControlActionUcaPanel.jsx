import { useState } from "react";
import { deleteUca } from "../api/stpaApi";
import { getUcaStatusLabel } from "../ucaCandidates";

export default function ControlActionUcaPanel({
  controlAction,
  ucas = [],
  isGenerating = false,
  error = "",
  onGenerate,
  onReportUpdated,
}) {
  const [deletingId, setDeletingId] = useState(null);
  const [deleteError, setDeleteError] = useState("");

  if (!controlAction) return null;

  async function rejectAndDelete(uca) {
    if (!window.confirm(`Reject and permanently delete ${uca.id}?`)) return;

    const reportId = localStorage.getItem("stpa_report_id");
    if (!reportId) {
      setDeleteError("No saved report is available.");
      return;
    }

    setDeletingId(uca.id);
    setDeleteError("");
    try {
      const data = await deleteUca(reportId, uca.id);
      if (typeof onReportUpdated === "function") {
        onReportUpdated(data.report);
      } else {
        window.location.reload();
      }
    } catch (deleteFailure) {
      setDeleteError(deleteFailure.message);
    } finally {
      setDeletingId(null);
    }
  }

  const hasGeneratedCandidates = ucas.length > 0;

  return (
    <div className="mt-5 rounded-2xl border border-indigo-200 bg-indigo-50 p-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="text-xs font-bold uppercase tracking-wide text-indigo-600">
            Selected control action
          </div>
          <div className="mt-1 font-semibold text-slate-900">
            {controlAction.id}: {controlAction.name || controlAction.control_action_name}
          </div>
          <div className="mt-1 text-sm text-slate-600">
            Found UCAs: {ucas.length}
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          {hasGeneratedCandidates ? (
            <button
              type="button"
              onClick={() => {
                if (
                  window.confirm(
                    `Delete all ${ucas.length} UCAs for ${controlAction.id}, including their loss scenarios and safety constraints, and generate new ones?`
                  )
                ) {
                  onGenerate?.(true);
                }
              }}
              disabled={isGenerating}
              className="rounded-xl border border-red-300 bg-white px-4 py-2 text-sm font-semibold text-red-700 hover:bg-red-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Replace all UCAs
            </button>
          ) : null}
          <button
            type="button"
            onClick={() => onGenerate?.(false)}
            disabled={isGenerating}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isGenerating
              ? "Generating UCAs..."
              : hasGeneratedCandidates
                ? "Generate more UCAs"
                : "Generate UCAs for this action"}
          </button>
        </div>
      </div>

      {error ? <div className="mt-3 text-sm text-red-700">{error}</div> : null}
      {deleteError ? <div className="mt-3 text-sm text-red-700">{deleteError}</div> : null}

      {ucas.length ? (
        <div className="mt-4 grid gap-2">
          {ucas.map((uca) => (
            <div key={uca.id} className="rounded-xl border border-indigo-100 bg-white p-3">
              <div className="flex items-center justify-between gap-3">
                <span className="text-xs font-bold text-indigo-700">{uca.id}</span>
                <div className="flex flex-wrap justify-end gap-1">
                  <span className="rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600">
                    {uca.uca_type || "UCA"}
                  </span>
                  <span className="rounded-full bg-amber-50 px-2 py-1 text-xs text-amber-800">
                    {getUcaStatusLabel(uca)}
                  </span>
                </div>
              </div>
              <p className="mt-2 text-sm text-slate-700">
                {uca.refined_description || uca.description || "No candidate description available."}
              </p>
              {uca.refined_context || uca.context_hint ? (
                <p className="mt-2 text-xs text-slate-500">
                  Context: {uca.refined_context || uca.context_hint}
                </p>
              ) : null}
              <button
                type="button"
                onClick={() => rejectAndDelete(uca)}
                disabled={deletingId === uca.id}
                className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700 disabled:opacity-50"
              >
                {deletingId === uca.id ? "Deleting..." : "Reject and delete"}
              </button>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}
