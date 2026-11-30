function LoadingState() {
    return (
        <div className="loading-state">
            <div className="loading-spinner"></div>
            <h3>Analyzing your research...</h3>
            <p>
                Please wait while ScholarLoop processes your research
                question and prepares the analysis.
            </p>
        </div>
    );
}

export default LoadingState;