import { useState } from "react";
import { generateLossScenarios } from "../api/stpaApi";
import { getReportUcaCandidates } from "../ucaCandidates";

export default function GenerateLossScenariosButton({
  reportId,
  report,
  onReportUpdated,
}) {
  const [isGenerating, setIsGenerating] = useState(false);
  const [status, setStatus] = useState("");
  const ucaCount = getReportUcaCandidates(report).length;

  async function handleClick() {
    setIsGenerating(true);
    setStatus("");
    try {
      const data = await generateLossScenarios(reportId);
      onReportUpdated(data.report);
      setStatus(`Generated ${data.loss_scenario_count || 0} loss scenarios.`);
    } catch (error) {
      setStatus(error.message || "Loss scenario generation failed.");
    } finally {
      setIsGenerating(false);
    }
  }

  return (
    <div>
      <button
        type="button"
        onClick={handleClick}
        disabled={!reportId || !ucaCount || isGenerating}
        className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {isGenerating ? "Generating..." : "Generate for all UCAs"}
      </button>
      <p className="mt-2 text-xs text-slate-500">
        {ucaCount} generated UCA{ucaCount === 1 ? "" : "s"}
      </p>
      {status ? <p role="status" className="mt-2 text-sm text-slate-700">{status}</p> : null}
    </div>
  );
}