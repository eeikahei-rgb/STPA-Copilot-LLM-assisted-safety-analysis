import { useEffect, useState } from "react";

export default function UCAModal({
  selectedItem,
  setSelectedItem,
  saveComment,
}) {

const [comment, setComment] =
    useState("");

useEffect(() => {

  if (selectedItem) {
  
    setComment(
        selectedItem.review_comment || ""
    );

}
  
}, [selectedItem]);

if (!selectedItem) {
    return null;
  }

  return (

  <div className="fixed inset-0 z-50 overflow-y-auto bg-black/40 p-4">
    <div className="mx-auto my-6 flex min-h-[calc(100vh-3rem)] max-w-2xl items-center">
      <div className="relative max-h-[calc(100vh-3rem)] w-full overflow-y-auto rounded-3xl bg-white p-6 shadow-2xl">
        <div className="flex items-start justify-between">
          <div>
            
            <h2 className="text-2xl font-bold">
              {selectedItem.id}
            </h2>

            <p className="mt-1 text-slate-500">
              Unsafe Control Action Details
            </p>
          </div>

          <button
            onClick={() =>
              setSelectedItem(null)
            }
            className="rounded-xl px-3 py-2 text-slate-500 hover:bg-slate-100"
          >
            ✕
          </button>

        </div>

        <div className="mt-6 space-y-5">

          <div>

            <div className="text-sm font-medium text-slate-500">
              Control Action
            </div>

            <div className="mt-1 text-lg font-medium">
              {selectedItem.control_action_name}
            </div>

          </div>

          <div>

            <div className="text-sm font-medium text-slate-500">
              Description
            </div>

            <div className="mt-1 rounded-2xl bg-slate-100 p-4">
              {selectedItem.refined_description ||
              selectedItem.description ||
                "No description available"}
            </div>

          </div>

          <div>
            <div className="text-sm font-medium text-slate-500">
              UCA Type
            </div>
            <div className="mt-2">
              <span className="rounded-full bg-blue-100 px-3 py-1 text-sm font-medium text-blue-700">
                {selectedItem.uca_type || "Unknown"}
              </span>
            </div>
          </div>

          <div>
            <div className="text-sm font-medium text-slate-500">
              Scoring
            </div>

            <div className="mt-2 grid grid-cols-2 gap-3">

              <div className="rounded-2xl bg-slate-100 p-4">
                <div className="text-xs text-slate-500">
                  Priority
                </div>

                <div
                  className={`mt-1 inline-flex rounded-full px-3 py-1 text-sm font-semibold ${
                    selectedItem.priority === "Critical"
                      ? "bg-purple-100 text-purple-700"
                      : selectedItem.priority === "High"
                      ? "bg-red-100 text-red-700"
                      : selectedItem.priority === "Medium"
                      ? "bg-yellow-100 text-yellow-700"
                      : "bg-green-100 text-green-700"
                  }`}
                >
                  {selectedItem.priority || "Unclassified"}
                </div>
              </div>

              <div className="rounded-2xl bg-slate-100 p-4">
                <div className="text-xs text-slate-500">
                  Relevance Score
                </div>

                <div className="mt-1 text-lg font-semibold">
                  {selectedItem.relevance_score ?? "N/A"}
                </div>
              </div>

              <div className="rounded-2xl bg-red-50 p-4">
                <div className="text-xs text-red-700">
                  LLM Severity
                </div>

                <div className="mt-1 text-lg font-semibold">
                  {selectedItem.llm_severity ?? "N/A"}
                </div>
              </div>

              <div className="rounded-2xl bg-orange-50 p-4">
                <div className="text-xs text-orange-700">
                  LLM Likelihood
                </div>

                <div className="mt-1 text-lg font-semibold">
                  {selectedItem.llm_likelihood ?? "N/A"}
                </div>
              </div>

            </div>
          </div>

          {selectedItem.filter_reason && (
          <div className="mt-3 rounded-2xl bg-indigo-50 p-4">
            <div className="text-sm font-medium text-indigo-700">
              Filtering / Scoring Explanation
            </div>
            <div className="mt-2 text-sm text-slate-700">
              {selectedItem.filter_reason}
            </div>
          </div>
          )}

          <div className="mt-4 rounded-2xl bg-indigo-50 p-4">
            <div className="text-sm font-medium text-indigo-700">
              LLM Reasoning
            </div>

            <div className="mt-2 text-sm text-slate-700">
              {selectedItem.llm_reasoning || "No LLM reasoning available"}
            </div>
          </div>

          <div>
            <div className="text-sm font-medium text-slate-500">
              Related Hazard
            </div>

            <div className="mt-1">
              {selectedItem.related_hazard_id}
            </div>

          </div>

          <div>

            <div className="text-sm font-medium text-slate-500">
              Review Status
            </div>

            <div className="mt-2">

              <span
                className={`rounded-full px-3 py-1 text-sm font-medium ${
                  selectedItem.review_status === "Approved"
                    ? "bg-green-100 text-green-700"
                    : selectedItem.review_status === "Rejected"
                    ? "bg-red-100 text-red-700"
                    : "bg-yellow-100 text-yellow-700"
                }`}
              >
                {selectedItem.review_status}
              </span>

            </div>

          </div>

          <div>

            <div className="text-sm font-medium text-slate-500">
              Reviewer
            </div>

            <div className="mt-1">
              {selectedItem.reviewed_by ||
                "Not reviewed"}
            </div>

          </div>

          <div>

            <div className="text-sm font-medium text-slate-500">
              Review Comment
            </div>

            <textarea
                value={comment}
                onChange={(e) =>
                    setComment(e.target.value)
                }
                placeholder="Write review comment..."
                className="mt-2 h-32 w-full resize rounded-2xl border border-slate-300 px-4 py-3 text-sm shadow-sm focus:border-blue-500 focus:outline-none"
            />

            <button
                 onClick={() =>
                saveComment(comment)
                }
                className="mt-3 rounded-2xl bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
            >
            Save Comment
            </button>
          </div>

        </div>

        <div className="mt-6 flex justify-end">

          <button
            onClick={() =>
              setSelectedItem(null)
            }
            className="rounded-2xl bg-slate-900 px-5 py-3 text-sm font-medium text-white hover:bg-slate-800"
          >
            Close
          </button>

        </div>

      </div>

    </div>
  </div>

  );
}
