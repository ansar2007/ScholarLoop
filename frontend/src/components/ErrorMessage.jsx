
function ErrorMessage({ message }) {
    return (
        <div className="error-message" role="alert">
            <h3>Something went wrong</h3>
            <p>{message || "Unable to complete the analysis. Please try again."}</p>
        </div>
    );
}

export default ErrorMessage;
