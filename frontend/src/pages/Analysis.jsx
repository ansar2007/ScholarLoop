
import { useState } from "react";
import "../styles/Analysis.css";
import AnalysisPanel from "../components/AnalysisPanel";
import LoadingState from "../components/LoadingState";
import ErrorMessage from "../components/ErrorMessage";

import { analyzeResearchGoal } from "../services/analysisService";

function Analysis() {
    const [researchGoal, setResearchGoal] = useState("");
    const [analysis, setAnalysis] = useState("");
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState("");

    async function handleAnalyze(event) {
        event.preventDefault();

        if (!researchGoal.trim()) {
            setError("Please enter your research goal.");
            return;
        }

        setLoading(true);
        setError("");
        setAnalysis("");

        try {
            const result = await analyzeResearchGoal(researchGoal.trim());

            if (result.success) {
                setAnalysis(result.analysis);
            } else {
                setError("Analysis could not be completed.");
            }
        } catch {
            setError("Something went wrong. Please try again.");
        } finally {
            setLoading(false);
        }
    }

    return (
        <main className="analysis-page">
            <header className="page-header">
                <h1>AI Research Analysis</h1>
                <p>
                    Enter your research goal and let ScholarLoop
                    help you explore it.
                </p>
            </header>

            <form className="analysis-form" onSubmit={handleAnalyze}>
                <label htmlFor="researchGoal">
                    What is your research goal?
                </label>

                <textarea
                    id="researchGoal"
                    value={researchGoal}
                    onChange={(event) => setResearchGoal(event.target.value)}
                    placeholder="Example: Explore the applications of machine learning in healthcare..."
                    rows={5}
                    required
                />

                <button type="submit" disabled={loading}>
                    {loading ? "Analyzing..." : "Analyze Research Goal"}
                </button>
            </form>

            {loading && <LoadingState />}

            {error && <ErrorMessage message={error} />}

            {analysis && <AnalysisPanel analysis={analysis} />}
        </main>
    );
}

export default Analysis;
