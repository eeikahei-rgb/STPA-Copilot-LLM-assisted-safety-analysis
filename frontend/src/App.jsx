import { useEffect, useState } from "react";
import OverviewPanel from "./components/OverviewPanel";
import GenerateForm from "./components/GenerateForm";
import ControlStructureGraph from "./components/ControlStructureGraph";
import ProjectSummaryCard from "./components/ProjectSummaryCard";
import PdfUpload from "./components/PdfUpload";
import ExportButtons from "./components/ExportButtons";
import {
  extractControlStructure,
  generateFullAnalysis,
  generateUcasForControlAction,
  createHazard,
  deleteHazard,
  createLoss,
  deleteLoss,
  loadReport,
  updateReview,
} from "./api/stpaApi";

export default function STPAFrontendStarter() {
  const [report, setReport] = useState(null);
  const [selectedOverview, setSelectedOverview] = useState(null);
  const [projectName, setProjectName] = useState("");
  const [systemDescription, setSystemDescription] = useState("");
  const [isExtracting, setIsExtracting] = useState(false);
  const [isGeneratingFull, setIsGeneratingFull] = useState(false);
  const [generatingActionId, setGeneratingActionId] = useState(null);
  const [generationError, setGenerationError] = useState("");
  const [reportId, setReportId] = useState(null);
  const [reviewSaving, setReviewSaving] = useState(false);

  useEffect(() => {
    const savedReportId = localStorage.getItem("stpa_report_id");
    if (!savedReportId) return;
    setReportId(savedReportId);
    loadReport(savedReportId)
      .then((data) => {
        setReport(data);
        setProjectName(data.project_name || "");
        setSystemDescription(data.system_description || "");
      })
      .catch((error) => console.error("Failed to load saved report", error));
  }, []);

  async function extractStructure() {
    setIsExtracting(true);
    setGenerationError("");
    try {
      const data = await extractControlStructure({
        id: crypto.randomUUID(),
        name: projectName,
        system_description: systemDescription,
      });
      setReportId(data.report_id);
      localStorage.setItem("stpa_report_id", data.report_id);
      setReport(data.report);
    } catch (error) {
      setGenerationError(error.message);
      console.error("Control-structure extraction failed", error);
    } finally {
      setIsExtracting(false);
    }
  }

  async function generateFullReport() {
    setIsGeneratingFull(true);
    setGenerationError("");

    try {
      const data = await generateFullAnalysis({
        id: crypto.randomUUID(),
        name: projectName,
        system_description: systemDescription,
      });

      setReportId(data.report_id);
      localStorage.setItem("stpa_report_id", data.report_id);
      setReport(data.report);
    } catch (error) {
      setGenerationError(error.message);
      console.error("Full report generation failed", error);
    } finally {
      setIsGeneratingFull(false);
    }
  }

async function generateUcas(
  controlActionId,
  regenerate = false
) {
  if (!reportId) return;

  setGeneratingActionId(controlActionId);
  setGenerationError("");

  try {
    const data =
      await generateUcasForControlAction(
        reportId,
        controlActionId,
        regenerate
      );

    setReport(data.report);
  } catch (error) {
    setGenerationError(
      error.message ||
        "UCA generation failed."
    );

    console.error(
      "UCA generation failed",
      error
    );
  } finally {
    setGeneratingActionId(null);
  }
}


  async function updateReviewStatus(itemId, status, comment) {
    if (!reportId) throw new Error("Save or generate a report before reviewing UCAs.");
    setReviewSaving(true);
    try {
      const data = await updateReview({
        report_id: reportId,
        item_id: itemId,
        status,
        reviewer: "Eero",
        comment: comment.trim(),
      });
      setReport(data.report);
    } finally {
      setReviewSaving(false);
    }
  }

  async function addReportHazard(hazard) {
    if (!reportId) throw new Error("Save or generate a report before adding hazards.");
    const data = await createHazard(reportId, hazard);
    setReport(data.report);
  }

  async function removeReportHazard(hazardId) {
    if (!reportId) throw new Error("No saved report is loaded.");
    const data = await deleteHazard(reportId, hazardId);
    setReport(data.report);
  }

  async function addReportLoss(loss) {
    if (!reportId) throw new Error("Save or generate a report before adding losses.");
    const data = await createLoss(reportId, loss);
    setReport(data.report);
  }

  async function removeReportLoss(lossId) {
    if (!reportId) throw new Error("No saved report is loaded.");
    const data = await deleteLoss(reportId, lossId);
    setReport(data.report);
  }

  return (
    <div className="workspace min-h-screen">
      <header className="workspace-masthead">
        <div className="workspace-masthead-inner">
          <div>
            <p className="workspace-eyebrow">Systems-theoretic process analysis</p>
            <h1>STPA Copilot</h1>
          </div>
          <p className="workspace-masthead-note">A workspace for human-led safety analysis</p>
        </div>
      </header>

      <main className="workspace-main">
        <section className="workspace-panel" aria-labelledby="pdf-panel-title">
          <div className="workspace-panel-header workspace-panel-header-blue">
            <h2 id="pdf-panel-title">Import system from PDF</h2>
            <span>01 / Import</span>
          </div>
          <PdfUpload
            setProjectName={setProjectName}
            setSystemDescription={setSystemDescription}
            onExtractionComplete={(result) => console.log("PDF extraction:", result)}
          />
        </section>

        <div className="workspace-project-grid">
          <section className="workspace-panel min-w-0" aria-labelledby="project-panel-title">
            <div className="workspace-panel-header workspace-panel-header-blue">
              <h2 id="project-panel-title">Project workspace</h2>
              <span>02 / Define</span>
            </div>
          <GenerateForm
            projectName={projectName}
            setProjectName={setProjectName}
            systemDescription={systemDescription}
            setSystemDescription={setSystemDescription}
            extractControlStructure={extractStructure}
            isExtracting={isExtracting}
            generateFullReport={generateFullReport}
            isGeneratingFull={isGeneratingFull}
            report={report}
            setReport={setReport}
            setReportId={setReportId}
          />
          {generationError ? <p className="mt-3 text-sm text-red-700">{generationError}</p> : null}
          </section>
          <div className="workspace-sidebar">
            <section className="workspace-panel" aria-labelledby="summary-panel-title">
              <div className="workspace-panel-header workspace-panel-header-blue">
                <h2 id="summary-panel-title">Project summary</h2>
                <span>Overview</span>
              </div>
              <ProjectSummaryCard report={report} />
            </section>
            <section className="workspace-panel" aria-labelledby="export-panel-title">
              <div className="workspace-panel-header workspace-panel-header-blue">
                <h2 id="export-panel-title">Export report</h2>
                <span>Download</span>
              </div>
              <div className="workspace-panel-content">
                <p className="text-sm text-slate-600">Download the currently loaded STPA analysis.</p>
                <div className="mt-4 flex flex-wrap items-start gap-3">
                  <ExportButtons report={report} />
                </div>
              </div>
            </section>
          </div>
        </div>

        <section className="workspace-panel min-w-0" aria-labelledby="structure-panel-title">
          <div className="workspace-panel-header workspace-panel-header-peach">
            <h2 id="structure-panel-title">System structure visualization</h2>
            <span>03 / Explore</span>
          </div>
          <div className="workspace-panel-content">
            <ControlStructureGraph
              report={report}
              onGenerateUcas={generateUcas}
              generatingActionId={generatingActionId}
              generationError={generationError}
            />
          </div>
        </section>

        <section className="workspace-panel min-w-0" aria-labelledby="overview-panel-title">
          <div className="workspace-panel-header workspace-panel-header-yellow">
            <h2 id="overview-panel-title">System overview</h2>
            <span>04 / Review</span>
          </div>
          <OverviewPanel
            report={report}
            selectedOverview={selectedOverview}
            setSelectedOverview={setSelectedOverview}
            reportId={reportId}
            onReportUpdated={setReport}
            onCreateHazard={addReportHazard}
            onDeleteHazard={removeReportHazard}
            onCreateLoss={addReportLoss}
            onDeleteLoss={removeReportLoss}
            onUpdateReview={updateReviewStatus}
            reviewSaving={reviewSaving}
          />
        </section>
      </main>
    </div>
  );
}
