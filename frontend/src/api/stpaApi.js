const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(options.headers || {}),
    },
    ...options,
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(
      data.detail ||
        data.error ||
        `Request failed (${response.status})`
    );
  }

  return data;
}

export function loadReport(reportId) {
  return request(`/projects/${encodeURIComponent(reportId)}`);
}

export function updateReview(item) {
  return request("/projects/review-item", {
    method: "POST",
    body: JSON.stringify(item),
  });
}

export function extractControlStructure(project) {
  return request("/projects/extract-control-structure", {
    method: "POST",
    body: JSON.stringify(project),
  });
}

export function generateFullAnalysis(
  project,
  minimumPriority = "Medium"
) {
  const query = new URLSearchParams({
    minimum_priority: minimumPriority,
  });

  return request(
    `/projects/generate-full-analysis?${query.toString()}`,
    {
      method: "POST",
      body: JSON.stringify(project),
    }
  );
}

export function generateUcasForControlAction(
  reportId,
  controlActionId,
  regenerate = false
) {
  return request(
    `/projects/${encodeURIComponent(reportId)}` +
      `/control-actions/${encodeURIComponent(controlActionId)}/ucas`,
    {
      method: "POST",
      body: JSON.stringify({ regenerate }),
    }
  );
}

export function deleteUca(reportId, ucaId) {
  return request(
    `/projects/${encodeURIComponent(reportId)}` +
      `/ucas/${encodeURIComponent(ucaId)}`,
    {
      method: "DELETE",
    }
  );
}

export function createHazard(reportId, hazard) {
  return request(
    `/projects/${encodeURIComponent(reportId)}/hazards`,
    {
      method: "POST",
      body: JSON.stringify(hazard),
    }
  );
}

export function deleteHazard(reportId, hazardId) {
  return request(
    `/projects/${encodeURIComponent(reportId)}` +
      `/hazards/${encodeURIComponent(hazardId)}`,
    {
      method: "DELETE",
    }
  );
}

export function createLoss(reportId, loss) {
  return request(
    `/projects/${encodeURIComponent(reportId)}/losses`,
    {
      method: "POST",
      body: JSON.stringify(loss),
    }
  );
}

export function deleteLoss(reportId, lossId) {
  return request(
    `/projects/${encodeURIComponent(reportId)}` +
      `/losses/${encodeURIComponent(lossId)}`,
    {
      method: "DELETE",
    }
  );
}

export function generateLossScenarios(
  reportId,
  options = {}
) {
  return request(
    `/projects/${encodeURIComponent(
      reportId
    )}/generate-loss-scenarios`,
    {
      method: "POST",
      body: JSON.stringify({
        regenerate:
          options.regenerate ?? false,
        refine_scenarios:
          options.refineScenarios ??
          true,
      }),
    }
  );
}
