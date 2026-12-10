export function getReportUcaCandidates(report) {
  const collections = [
    "unsafe_control_actions",
    "unsupported_uca_candidates",
    "failed_uca_candidates",
    "unattempted_uca_candidates",
    "rejected_uca_candidates",
  ];
  const seen = new Set();

  return collections
    .flatMap((key) => (Array.isArray(report?.[key]) ? report[key] : []))
    .filter((uca) => {
      const id = String(uca?.id || "");
      if (!id || seen.has(id)) return false;
      seen.add(id);
      return true;
    });
}

export function getUcaStatusLabel(uca) {
  const status = String(uca?.refinement_status || "provisional").toLowerCase();
  if (status === "refined") return "Refined";
  if (status === "unsupported") return "Unsupported candidate";
  if (status === "failed") return "Refinement failed";
  if (status === "selected") return "Selected for refinement";
  return "Candidate";
}