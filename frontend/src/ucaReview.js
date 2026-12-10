export const REVIEW_CHOICES = [
    { value: "Approved", label: "Correct and useful", color: "green" },
    { value: "Needs Human Input", label: "Correct but requires human input", color: "orange" },
    { value: "Rejected", label: "Incorrect", color: "red" },
];

export function reviewStatus(uca) {
    return uca.review_status || "Pending";
}

export function reviewLabel(status) {
    return REVIEW_CHOICES.find((choice) => choice.value === status)?.label || status;
}

export function reviewCounts(ucas) {
    return ucas.reduce((counts, uca) => {
        const status = reviewStatus(uca);
        counts[status] = (counts[status] || 0) + 1;
        return counts;
    }, {});
}
