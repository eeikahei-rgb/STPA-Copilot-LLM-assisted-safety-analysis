const formatList = (value) =>
  Array.isArray(value)
    ? value.filter(Boolean).join("; ")
    : value || "";

const formatSection = (heading, items, fields) => {
  if (!Array.isArray(items) || items.length === 0) return "";

  const lines = items.flatMap((item) => {
    if (!item || typeof item !== "object") return [];
    const name = item.name || "Unnamed item";
    const details = fields.flatMap(([key, label]) => {
      const value = formatList(item[key]);
      return value ? [`  ${label}: ${value}`] : [];
    });
    return [`- ${name}`, ...details];
  });

  return lines.length ? `## ${heading}\n${lines.join("\n")}` : "";
};

export const formatExtractedSystemDescription = (extraction) => {
  if (typeof extraction === "string") return extraction;
  if (!extraction || typeof extraction !== "object") return "";

  const sections = [
    extraction.brief_explanation || extraction.system_description || "",
    formatSection("Controllers", extraction.controllers, [
      ["id", "Controller ID"],
      ["responsibility", "Responsibility"],
    ]),
    formatSection("Controlled processes", extraction.controlled_processes, [
      ["id", "Controlled Process ID"],
      ["source_controller_id", "Source Controller ID"],
      ["description", "Description"],
    ]),
    formatSection("Control actions", extraction.control_actions, [
      ["id", "Control Action ID"],
      ["source_controller", "Source controller"],
      ["target_type", "Target type"],
      ["target_id", "Target ID"],
      ["target", "Target"],
      ["intended_effect", "Intended effect"],
      ["applicable_states", "Applicable states"],
      ["required_when", "Required when"],
      ["prohibited_when", "Prohibited when"],
      ["permitted_or_harmless_when", "Permitted or harmless when"],
    ]),
    formatSection("Feedback", extraction.feedback, [
      ["id", "Feedback ID"],
      ["source_type", "Source type"],
      ["source_id", "Source ID"],
      ["target_controller", "Target controller"],
      ["purpose", "Purpose"],
      ["observable_form", "Observable form"],
    ]),
    formatSection("System states", extraction.system_states, [
      ["description", "Description"],
      ["controller_authority", "Controller authority"],
      ["permitted_actions", "Permitted actions"],
      ["prohibited_actions", "Prohibited actions"],
      ["entry_condition", "Entry condition"],
      ["exit_condition", "Exit condition"],
    ]),
  
  ];

  if (Array.isArray(extraction.assumptions) && extraction.assumptions.length) {
    sections.push(
      `## Assumptions\n${extraction.assumptions
        .filter(Boolean)
        .map((item) => `- ${item}`)
        .join("\n")}`
    );
  }

  sections.push("## Hazards\n");

  return sections.filter(Boolean).join("\n\n");
};

export default function GenerateForm({
  projectName,
  setProjectName,
  systemDescription,
  setSystemDescription,
  extractControlStructure,
  isExtracting,
  generateFullReport,
  isGeneratingFull,
  report,
  setReport,
  setReportId,
}) {
  const displayedDescription =
    typeof systemDescription === "string"
      ? systemDescription
      : formatExtractedSystemDescription(systemDescription);

  const clearReport = () => {
    localStorage.removeItem("stpa_report_id");
    if (typeof setReport === "function") setReport(null);
    if (typeof setReportId === "function") setReportId(null);
  };

  return (

    <div className="workspace-panel-content">

      <div>

        <h3 className="text-xl font-bold tracking-tight text-slate-900">

          {isExtracting
            ? "Extracting Control Structure..."
            : report
            ? report.project_name
            : "Define your system"}

        </h3>

        <p className="mt-2 text-slate-600">
          Review, visualize, and validate AI-generated STPA analyses.
        </p>

      </div>

      <div className="mt-6 space-y-4">

        <input
          type="text"
          placeholder="Project name"
          value={projectName}
          onChange={(e) =>
            setProjectName(e.target.value)
          }
          className="w-full rounded-2xl border border-slate-300 px-4 py-3 text-sm shadow-sm focus:border-blue-500 focus:outline-none"
        />

        <textarea
          placeholder="Enter detailed system description..."
          value={displayedDescription}
          onChange={(e) =>
            setSystemDescription(e.target.value)
          }
          className="min-h-[20rem] w-full resize-y whitespace-pre-wrap rounded-2xl border border-slate-300 px-4 py-3 font-mono text-sm leading-6 shadow-sm focus:border-blue-500 focus:outline-none"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">

          <div className="text-sm text-slate-500">

            {displayedDescription.length}
            {" "}characters

          </div>

          <button
            onClick={extractControlStructure}
            disabled={
              isExtracting ||
              isGeneratingFull ||
              !projectName ||
              !displayedDescription
            }
            className="rounded-2xl bg-slate-900 px-6 py-3 text-sm font-medium text-white shadow transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >

            {isExtracting
              ? "Extracting..."
              : "Extract Control Structure"}

          </button>

          <button
            type="button"
            onClick={generateFullReport}
            disabled={
              isGeneratingFull ||
              isExtracting ||
              !projectName ||
              !displayedDescription
            }
            className="rounded-2xl bg-blue-700 px-6 py-3 text-sm font-medium text-white shadow transition hover:bg-blue-600 disabled:cursor-not-allowed disabled:opacity-50"
            title="Run the complete STPA workflow and generate UCAs from every extracted control action"
          >
            {isGeneratingFull
              ? "Generating Full Report..."
              : "Generate Full Report"}
          </button>

          <button
            onClick={clearReport}
            className="rounded-2xl border border-slate-300 px-4 py-2 text-sm hover:bg-slate-100"
            >
            Clear Report
            </button>

        </div>

      </div>

    </div>

  );
}
