
import ReactMarkdown from "react-markdown";

function AnalysisPanel({ analysis }) {
    return (
        <section className="analysis-panel">
            <h2>Research Analysis</h2>

            <div className="analysis-content">
                {analysis ? (
                    <ReactMarkdown>{analysis}</ReactMarkdown>
                ) : (
                    <p>No analysis available yet.</p>
                )}
            </div>
        </section>
    );
}

export default AnalysisPanel;
