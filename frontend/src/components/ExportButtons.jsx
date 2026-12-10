import { reviewLabel } from "../ucaReview";

function downloadFile(
  content,
  filename,
  contentType
) {
  const blob = new Blob(
    [content],
    {
      type: contentType,
    }
  );

  const url =
    URL.createObjectURL(blob);

  const link =
    document.createElement("a");

  link.href = url;
  link.download = filename;
  link.style.display = "none";

  document.body.appendChild(link);
  link.click();
  link.remove();

  window.setTimeout(() => {
    URL.revokeObjectURL(url);
  }, 0);
}


function omitNullValues(value) {
  if (Array.isArray(value)) {
    return value
      .filter((item) => item !== null)
      .map(omitNullValues);
  }

  if (value && typeof value === "object") {
    return Object.entries(value).reduce((result, [key, item]) => {
      if (item !== null) {
        result[key] = omitNullValues(item);
      }
      return result;
    }, {});
  }

  return value;
}
function safeFilename(value) {
  return (
    value
      ?.trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
    || "stpa-report"
  );
}


function createMarkdownReport(report) {
  const summary =
    report?.summary || {};

  const controlStructure =
    report?.control_structure || {};

  const missionPhases =
    controlStructure.mission_phases || [];

  const controllers =
    controlStructure.controllers || [];

  const controlledProcesses =
    controlStructure.controlled_processes || [];

  const controlActions =
    controlStructure.control_actions || [];

  const feedback =
    controlStructure.feedback ||
    controlStructure.feedback_paths ||
    [];

  const losses =
    report?.losses || [];

  const hazards =
    report?.hazards || [];

  const validationIssues =
    report?.validation_issues || [];

  const ucas =
    report?.unsafe_control_actions || [];

  const isRefinedUca = (uca) =>
    uca?.refinement_status === "refined" ||
    Boolean(
      uca?.refined_description ||
      uca?.refined_context ||
      uca?.context_key
    );

  const isFailedUca = (uca) =>
    uca?.refinement_status === "failed";

  const refinedUcas =
    ucas.filter(isRefinedUca);

  const failedUcas =
    ucas.filter(isFailedUca);

  const provisionalUcas =
    ucas.filter(
      (uca) =>
        !isRefinedUca(uca) &&
        !isFailedUca(uca)
    );

  const scenarios =
    report?.loss_scenarios ||
    report?.causal_scenarios ||
    [];

  const lines = [
    `# ${report?.project_name || "STPA Report"}`,
    "",
    `**Project ID:** ${
      report?.project_id || "Not specified"
    }`,
    "",
    "## System Description",
    "",
    report?.system_description || "Not provided.",
    "",
    "## Summary",
    "",
    `- Operational modes / mission phases: ${
      summary.total_mission_phases ??
      missionPhases.length
    }`,
    `- Controllers: ${
      summary.total_controllers ??
      controllers.length
    }`,
    `- Controlled processes: ${
      summary.total_controlled_processes ??
      controlledProcesses.length
    }`,
    `- Control actions: ${
      summary.total_control_actions ??
      controlActions.length
    }`,
    `- Feedback paths: ${
      summary.total_feedback_paths ??
      feedback.length
    }`,
    `- Losses: ${losses.length}`,
    `- Hazards: ${hazards.length}`,
    `- Unsafe Control Actions: ${
      summary.total_ucas ?? ucas.length
    }`,
    `- Refined UCAs: ${
      summary.refined_ucas ??
      refinedUcas.length
    }`,
    `- Provisional UCAs: ${
      summary.provisional_ucas ??
      provisionalUcas.length
    }`,
    `- Failed UCA refinements: ${
      summary.failed_uca_refinements ??
      failedUcas.length
    }`,
    `- UCA refinement limit: ${
      summary.refinement_limit ??
      "Not specified"
    }`,
    `- UCA refinement complete: ${
      summary.refinement_complete === true
        ? "Yes"
        : "No"
    }`,
    `- Loss scenarios: ${
      summary.total_loss_scenarios ??
      scenarios.length
    }`,
    `- Validation issues: ${
      summary.total_validation_issues ??
      validationIssues.length
    }`,
    "",
  ];

  // -------------------------------------------------------
  // Losses
  // -------------------------------------------------------

  lines.push(
    "## Losses",
    ""
  );

  if (losses.length === 0) {
    lines.push(
      "No losses were identified.",
      ""
    );
  } else {
    losses.forEach((loss) => {
      lines.push(
        `- **${loss.id}:** ${
          loss.description ||
          "No description available."
        }`
      );
    });

    lines.push("");
  }

  // -------------------------------------------------------
  // Hazards
  // -------------------------------------------------------

  lines.push(
    "## Hazards",
    ""
  );

  if (hazards.length === 0) {
    lines.push(
      "No hazards were identified.",
      ""
    );
  } else {
    hazards.forEach((hazard) => {
      const relatedLossIds =
        hazard.related_losses || [];

      const relatedLosses =
        losses.filter((loss) =>
          relatedLossIds
            .map(String)
            .includes(String(loss.id))
        );

      lines.push(
        `### ${hazard.id}`,
        "",
        hazard.description ||
          "No description available.",
        "",
        "**Related losses:**",
        ""
      );

      if (relatedLosses.length > 0) {
        relatedLosses.forEach((loss) => {
          lines.push(
            `- **${loss.id}:** ${
              loss.description ||
              "No description available."
            }`
          );
        });
      } else if (relatedLossIds.length > 0) {
        relatedLossIds.forEach((lossId) => {
          lines.push(
            `- ${lossId}`
          );
        });
      } else {
        lines.push(
          "- No related losses specified."
        );
      }

      lines.push("");
    });
  }

  // -------------------------------------------------------
  // Control structure
  // -------------------------------------------------------

  lines.push(
    "## Control Structure",
    "",
    "### Operational Modes / Mission Phases",
    ""
  );

  if (missionPhases.length === 0) {
    lines.push(
      "No operational modes or mission phases were identified.",
      ""
    );
  } else {
    missionPhases.forEach((phase) => {
      lines.push(
        `- **${phase.id}: ${phase.name}**${
          phase.description
            ? `: ${phase.description}`
            : ""
        }`
      );
    });

    lines.push("");
  }

  lines.push(
    "### Controllers",
    ""
  );

  if (controllers.length === 0) {
    lines.push(
      "No controllers were identified.",
      ""
    );
  } else {
    controllers.forEach((controller) => {
      const relatedActions =
        controlActions.filter(
          (action) =>
            String(
              action.source_controller
            ) === String(controller.id)
        );

      const relatedFeedback =
        feedback.filter(
          (item) =>
            String(
              item.target_controller
            ) === String(controller.id)
        );

      lines.push(
        `#### ${controller.id}: ${controller.name}`,
        "",
        controller.description ||
          "No description available.",
        "",
        "**Control actions:**",
        ""
      );

      if (relatedActions.length > 0) {
        relatedActions.forEach((action) => {
          lines.push(
            `- ${action.id}: ${action.name}`
          );
        });
      } else {
        lines.push(
          "- No outgoing control actions."
        );
      }

      lines.push(
        "",
        "**Received feedback:**",
        ""
      );

      if (relatedFeedback.length > 0) {
        relatedFeedback.forEach((item) => {
          lines.push(
            `- ${item.id}: ${item.name}`
          );
        });
      } else {
        lines.push(
          "- No incoming feedback."
        );
      }

      lines.push("");
    });
  }

  lines.push(
    "### Controlled Processes",
    ""
  );

  if (controlledProcesses.length === 0) {
    lines.push(
      "No controlled processes were identified.",
      ""
    );
  } else {
    controlledProcesses.forEach((process) => {
      lines.push(
        `- **${process.id}: ${process.name}**${
          process.description
            ? `: ${process.description}`
            : ""
        }`
      );
    });

    lines.push("");
  }

  lines.push(
    "### Control Actions",
    ""
  );

  if (controlActions.length === 0) {
    lines.push(
      "No control actions were identified.",
      ""
    );
  } else {
    controlActions.forEach((action) => {
      const sourceController =
        controllers.find(
          (controller) =>
            String(controller.id) ===
            String(
              action.source_controller
            )
        );

      const targetType =
        action.target_type ||
        (
          action.target_controller
            ? "controller"
            : "controlled_process"
        );

      const targetId =
        action.target_id ||
        action.target_process ||
        action.target_controller ||
        action.target;

      const targetName =
        targetType === "controller"
          ? controllers.find(
              (controller) =>
                String(controller.id) ===
                String(targetId)
            )?.name
          : controlledProcesses.find(
              (process) =>
                String(process.id) ===
                String(targetId)
            )?.name;

      lines.push(
        `#### ${action.id}: ${action.name}`,
        "",
        `- **Source controller:** ${
          sourceController?.name ||
          action.source_controller ||
          "Not specified"
        }`,
        `- **Target type:** ${
          targetType === "controller"
            ? "Controller"
            : "Controlled process"
        }`,
        `- **Target:** ${
          targetName ||
          targetId ||
          "Not specified"
        }`,
        `- **Description:** ${
          action.description ||
          "No description available."
        }`,
        ""
      );
    });
  }

  lines.push(
    "### Feedback Paths",
    ""
  );

  if (feedback.length === 0) {
    lines.push(
      "No feedback paths were identified.",
      ""
    );
  } else {
    feedback.forEach((item) => {
    const sourceType =
      item.source_type ||
      "controlled_process";

    const sourceId =
      item.source_id ||
      item.source_process ||
      item.source;

    let sourceName = sourceId;

    if (sourceType === "controlled_process") {
      sourceName =
        controlledProcesses.find(
          (process) =>
            String(process.id) ===
            String(sourceId)
        )?.name ||
        sourceId;
    } else if (sourceType === "controller") {
      sourceName =
        controllers.find(
          (controller) =>
            String(controller.id) ===
            String(sourceId)
        )?.name ||
        sourceId;
    }

    const targetController =
      controllers.find(
        (controller) =>
          String(controller.id) ===
          String(item.target_controller)
      );

    lines.push(
      `#### ${item.id}: ${item.name}`,
      "",
      `- **Source type:** ${sourceType}`,
      `- **Source:** ${
        sourceName ||
        "Not specified"
      }`,
      `- **Target controller:** ${
        targetController?.name ||
        item.target_controller ||
        "Not specified"
      }`,
      `- **Description:** ${
        item.description ||
        "No description available."
      }`,
      ""
    );
  });
  }

  // -------------------------------------------------------
  // Validation
  // -------------------------------------------------------

  lines.push(
    "## Validation Issues",
    ""
  );

  if (validationIssues.length === 0) {
    lines.push(
      "No validation issues were reported.",
      ""
    );
  } else {
    validationIssues.forEach((issue) => {
      if (typeof issue === "string") {
        lines.push(`- ${issue}`);
      } else {
        lines.push(
          `- ${
            issue.description ||
            issue.message ||
            JSON.stringify(issue)
          }`
        );
      }
    });

    lines.push("");
  }

  // -------------------------------------------------------
  // UCAs
  // -------------------------------------------------------

  lines.push(
    "## UCA Refinement Status",
    "",
    `- **Refined:** ${refinedUcas.length}`,
    `- **Provisional:** ${provisionalUcas.length}`,
    `- **Failed:** ${failedUcas.length}`,
    ""
  );

  if (refinedUcas.length > 0) {
    lines.push(
      "### Refined UCA Index",
      ""
    );

    refinedUcas.forEach((uca) => {
      lines.push(
        `- **${uca.id}:** ${
          uca.control_action_name ||
          "Control action not specified"
        }`
      );
    });

    lines.push("");
  }
  
  lines.push(
    "## Unsafe Control Actions",
    ""
  );

  if (ucas.length === 0) {
    lines.push(
      "No Unsafe Control Actions were generated.",
      ""
    );
  } else {
    ucas.forEach((uca) => {
      const refinementStatus =
        uca.refinement_status ||
        (
          isRefinedUca(uca)
            ? "refined"
            : "provisional"
        );

      const displayedDescription =
        refinementStatus === "refined"
          ? (
              uca.refined_description ||
              uca.description ||
              "No description available."
            )
          : (
              uca.description ||
              "No description available."
            );
      const relatedHazards =
        uca.related_hazards?.length
          ? uca.related_hazards
          : uca.related_hazard_id
          ? [
              {
                id: uca.related_hazard_id,
                description:
                  uca.related_hazard_description,
              },
            ]
          : [];

      lines.push(
        `### ${uca.id}: ${
          uca.control_action_name ||
          "Control action not specified"
        }`,
        "",
        `- **Source controller:** ${
          uca.source_controller_name ||
          uca.source_controller_id ||
          "Not specified"
        }`,
        `- **UCA type:** ${
          uca.uca_type || "Not specified"
        }`,
        `- **Refinement status:** ${
          refinementStatus
        }`,
        `- **Operational mode / phase:** ${
          uca.mission_phase_name ||
          "No specific mode or phase"
        }`,
        `- **Priority:** ${
          uca.priority || "Not specified"
        }`,
        `- **Review status:** ${
          reviewLabel(uca.review_status || "Pending")
        }`,
        `- **Reviewed by:** ${
          uca.reviewed_by || "Not specified"
        }`,
        ""
      );

      if (uca.review_comment) {
        lines.push(
          `- **Review comment:** ${uca.review_comment}`,
          ""
        );
      }

      lines.push(
        "**Description:**",
        "",
        displayedDescription,
        ""
      );

      // Export only the preferred UCA description. The original remains in JSON.

      if (
        refinementStatus === "refined" &&
        uca.refined_context
      ) {
        lines.push(
          `- **Refined context:** ${
            uca.refined_context
          }`
        );
      }

      if (
        refinementStatus === "refined" &&
        uca.context_key
      ) {
        lines.push(
          `- **Canonical context key:** ${
            uca.context_key
          }`
        );
      }

      if (
        refinementStatus === "refined" &&
        uca.refinement_rationale
      ) {
        lines.push(
          `- **Refinement rationale:** ${
            uca.refinement_rationale
          }`
        );
      }

      if (
        refinementStatus === "failed" &&
        uca.refinement_error
      ) {
        lines.push(
          `- **Refinement error:** ${
            uca.refinement_error
          }`
        );
      }

      if (uca.filter_reason) {
        lines.push(
          `- **Association reasoning:** ${uca.filter_reason}`
        );
      }

      if (uca.llm_severity != null) {
        lines.push(
          `- **LLM severity:** ${uca.llm_severity}`
        );
      }

      if (uca.llm_likelihood != null) {
        lines.push(
          `- **LLM likelihood:** ${uca.llm_likelihood}`
        );
      }

      if (uca.llm_reasoning) {
        lines.push(
          `- **LLM scoring rationale:** ${uca.llm_reasoning}`
        );
      }

      lines.push(
        "",
        "**Related hazards:**",
        ""
      );

      if (relatedHazards.length === 0) {
        lines.push(
          "- No related hazards specified."
        );
      } else {
        relatedHazards.forEach((hazard) => {
          lines.push(
            `- **${hazard.id}**${
              hazard.description
                ? `: ${hazard.description}`
                : ""
            }`
          );
        });
      }

      lines.push("");
    });
  }

  // -------------------------------------------------------
  // Loss scenarios
  // -------------------------------------------------------

  lines.push(
    "## Loss Scenarios",
    ""
  );

  if (scenarios.length === 0) {
    lines.push(
      "No loss scenarios were generated.",
      ""
    );
  } else {
    scenarios.forEach((scenario) => {
      const displayedDescription =
        scenario.refined_scenario_description ||
        scenario.scenario_description ||
        scenario.description ||
        "No scenario description available.";

      const displayedCauses =
        scenario.refined_possible_causes?.length
          ? scenario.refined_possible_causes
          : scenario.possible_causes || [];

      const displayedMitigations =
        scenario
          .refined_suggested_mitigations
          ?.length
          ? scenario
              .refined_suggested_mitigations
          : scenario.suggested_mitigations ||
            [];

      const relatedLossIds =
        scenario.related_loss_ids || [];

      const relatedLossDescriptions =
        scenario
          .related_loss_descriptions || [];

      lines.push(
        `### ${scenario.id}`,
        "",
        displayedDescription,
        "",
        `- **Category:** ${
          scenario.scenario_category ||
          "Not specified"
        }`,
        `- **Source UCA:** ${
          scenario.source_uca_id ||
          "Not specified"
        }`,
        `- **Control action:** ${
          scenario.control_action_name ||
          scenario.control_action_id ||
          "Not specified"
        }`,
        `- **Related hazard:** ${
          scenario.related_hazard_id ||
          "Not specified"
        }${
          scenario.related_hazard_description
            ? `: ${scenario.related_hazard_description}`
            : ""
        }`,
        `- **Priority:** ${
          scenario.priority ||
          "Not specified"
        }`,
        `- **Review status:** ${
          scenario.review_status ||
          "Pending"
        }`,
        ""
      );

      lines.push(
        "**Related losses:**",
        ""
      );

      if (relatedLossIds.length === 0) {
        lines.push(
          "- No related losses specified."
        );
      } else {
        relatedLossIds.forEach(
          (lossId, index) => {
            const description =
              relatedLossDescriptions[index];

            lines.push(
              `- **${lossId}**${
                description
                  ? `: ${description}`
                  : ""
              }`
            );
          }
        );
      }

      lines.push(
        "",
        "**Possible causes:**",
        ""
      );

      if (displayedCauses.length === 0) {
        lines.push(
          "- No possible causes specified."
        );
      } else {
        displayedCauses.forEach((cause) => {
          lines.push(`- ${cause}`);
        });
      }

      lines.push(
        "",
        "**Suggested mitigations:**",
        ""
      );

      if (displayedMitigations.length === 0) {
        lines.push(
          "- No suggested mitigations specified."
        );
      } else {
        displayedMitigations.forEach(
          (mitigation) => {
            lines.push(
              `- ${mitigation}`
            );
          }
        );
      }

      if (scenario.refinement_rationale) {
        lines.push(
          "",
          `**Refinement rationale:** ${scenario.refinement_rationale}`
        );
      }

      if (scenario.review_comment) {
        lines.push(
          "",
          `**Review comment:** ${scenario.review_comment}`
        );
      }

      if (
        scenario.refined_scenario_description &&
        scenario.scenario_description
      ) {
        lines.push(
          "",
          "<details>",
          "<summary>Original loss scenario</summary>",
          "",
          scenario.scenario_description,
          "",
          "</details>"
        );
      }

      lines.push("");
    });
  }

  return lines.join("\n");
}


export default function ExportButtons({
  report,
}) {
  const exportJson = () => {
    if (!report) {
      return;
    }

    const filename =
      `${safeFilename(
        report.project_name
      )}.json`;

    const exportReport = omitNullValues(report);
    delete exportReport.safety_constraints;
    if (exportReport.summary) {
      exportReport.summary = { ...exportReport.summary };
      delete exportReport.summary.total_safety_constraints;
    }

    downloadFile(
      JSON.stringify(
        exportReport,
        null,
        2
      ),
      filename,
      "application/json"
    );
  };


  const exportMarkdown = () => {
    if (!report) {
      return;
    }

    try {
      const markdown =
        createMarkdownReport(report);

      const filename =
        `${safeFilename(
          report.project_name
        )}.md`;

      downloadFile(
        markdown,
        filename,
        "text/markdown;charset=utf-8"
      );
    } catch (error) {
      console.error(
        "Markdown export failed:",
        error
      );
    }
  };


  return (
    <div className="flex flex-wrap gap-3">

      <button
        type="button"
        onClick={exportJson}
        disabled={!report}
        className="rounded-2xl bg-blue-600 px-5 py-3 text-sm font-medium text-white shadow-sm transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
      >
        Export JSON
      </button>

      <button
        type="button"
        onClick={exportMarkdown}
        disabled={!report}
        className="rounded-2xl bg-slate-900 px-5 py-3 text-sm font-medium text-white shadow-sm transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
      >
        Export Markdown
      </button>

    </div>
  );
}
