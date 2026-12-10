import test from "node:test";
import assert from "node:assert/strict";
import { reviewCounts, reviewLabel, reviewStatus } from "./ucaReview.js";

test("legacy and new review statuses use the requested labels", () => {
    assert.equal(reviewLabel("Approved"), "Correct and useful");
    assert.equal(reviewLabel("Needs Human Input"), "Correct but requires human input");
    assert.equal(reviewLabel("Rejected"), "Incorrect");
    assert.equal(reviewStatus({}), "Pending");
});

test("mixed heatmap cells retain counts for every outcome", () => {
    assert.deepEqual(reviewCounts([
        { review_status: "Approved" },
        { review_status: "Approved" },
        { review_status: "Needs Human Input" },
        { review_status: "Rejected" },
        {},
    ]), { Approved: 2, "Needs Human Input": 1, Rejected: 1, Pending: 1 });
});
