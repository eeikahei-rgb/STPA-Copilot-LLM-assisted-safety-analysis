import { getReportUcaCandidates } from "../ucaCandidates";

export default function ProjectSummaryCard({
  report,
}) {

  if (!report) {
    return (
      <div className="workspace-panel-content text-sm text-slate-600">
        No project loaded yet. Import a PDF or define a system to get started.
      </div>
    );
  }
  const ucaCount = getReportUcaCandidates(report).length;

  return (

    <div className="workspace-panel-content">

      <div className="rounded-2xl border border-slate-200 bg-white p-4">

        <div className="flex items-start justify-between gap-3">

          <div>

            <h3 className="font-semibold">
              {report.project_name}
            </h3>

            <p className="mt-1 text-sm text-slate-500">
              ID: {report.project_id}
            </p>

          </div>

          <span className="rounded-full bg-green-100 px-3 py-1 text-xs font-medium text-green-700">
            Loaded
          </span>

        </div>

        <div className="mt-4 grid grid-cols-2 gap-3 text-center text-sm">

          <div className="rounded-2xl bg-slate-100 p-3">

            <div className="font-bold">
              {report?.control_structure
                ?.controllers?.length || 0}
            </div>

            <div className="text-xs text-slate-500">
              Controllers
            </div>

          </div>

          <div className="rounded-2xl bg-green-50 p-3">

            <div className="font-bold">
              {report?.hazards?.length || 0}
            </div>

            <div className="text-xs text-slate-500">
              Hazards
            </div>

          </div>

          <div className="rounded-2xl bg-red-50 p-3">

            <div className="font-bold">
              {report?.losses?.length || 0}
            </div>

            <div className="text-xs text-red-700">
              Losses
            </div>

          </div>

          <div className="rounded-2xl bg-yellow-50 p-3">

            <div className="font-bold">
              {ucaCount}
            </div>

            <div className="text-xs text-yellow-700">
              UCAs / candidates
            </div>

          </div>

        </div>

      </div>

    </div>

  );
}