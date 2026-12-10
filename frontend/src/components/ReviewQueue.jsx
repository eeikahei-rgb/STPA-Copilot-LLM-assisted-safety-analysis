export default function ReviewQueue({
  reviewItems,
  updateReviewStatus,
  setSelectedItem,
}) {

  return (

    <div className="rounded-3xl bg-white p-5 shadow-sm">

      <div className="mb-4 flex flex-col gap-3">

        <div>
          <h2 className="text-xl font-semibold">
            UCA Review Queue
          </h2>

          <p className="text-sm text-slate-500">
            Review and validate unsafe control actions.
          </p>
        </div>

        <input
          className="w-full rounded-2xl border border-slate-300 px-4 py-3 text-sm shadow-sm"
          placeholder="Search UCA"
        />

      </div>

      <div className="mt-5 max-h-[700px] space-y-4 overflow-y-auto pr-2">

        {reviewItems.map((item) => (

          <div
            key={item.id}
            className="rounded-2xl border border-slate-200 p-4"
          >

            <div className="flex items-start justify-between gap-3">

              <div>
                <div className="text-sm text-slate-500">
                  {item.id}
                </div>

                <div className="font-semibold break-words">
                  {item.control_action_name}
                </div>

                <div className="mt-1 text-sm text-slate-600">
                  Hazard: {item.related_hazard_id}
                </div>
              </div>

              <span
                className={`rounded-full px-2 py-1 text-xs font-medium ${
                  item.review_status === "Approved"
                    ? "bg-green-100 text-green-700"
                    : item.review_status === "Rejected"
                    ? "bg-red-100 text-red-700"
                    : "bg-yellow-100 text-yellow-700"
                }`}
              >
                {item.review_status}
              </span>

            </div>

            <div className="mt-4 flex gap-2">

              <button
                onClick={() =>
                  updateReviewStatus(
                    item.id,
                    "Approved"
                  )
                }
                className="rounded-xl bg-green-600 px-3 py-2 text-sm text-white hover:bg-green-700"
              >
                Approve
              </button>

              <button
                onClick={() =>
                  updateReviewStatus(
                    item.id,
                    "Rejected"
                  )
                }
                className="rounded-xl bg-red-600 px-3 py-2 text-sm text-white hover:bg-red-700"
              >
                Reject
              </button>

              <button
                onClick={() =>
                  setSelectedItem(item)
                }
                className="rounded-xl border border-slate-300 px-3 py-2 text-sm hover:bg-slate-100"
              >
                View Details
              </button>

            </div>

          </div>

        ))}

      </div>

    </div>

  );
}