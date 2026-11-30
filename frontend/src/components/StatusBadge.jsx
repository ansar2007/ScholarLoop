
const statusLabels = {
    pending: "Pending",
    processing: "Processing",
    completed: "Completed",
    failed: "Failed",
};

function StatusBadge({ status = "pending" }) {
    const normalizedStatus = statusLabels[status]
        ? status
        : "pending";

    return (
        <span className={`status-badge status-badge--${normalizedStatus}`}>
            {statusLabels[normalizedStatus]}
        </span>
    );
}

export default StatusBadge;
