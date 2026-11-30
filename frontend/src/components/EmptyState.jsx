
import { BookOpen } from "lucide-react";

function EmptyState() {
    return (
        <div className="empty-state">
            <BookOpen size={42} strokeWidth={1.5} />

            <h3>Your library is empty</h3>

            <p>
                You haven't saved any research papers yet.
                Start exploring and save papers to find them here.
            </p>
        </div>
    );
}

export default EmptyState;
