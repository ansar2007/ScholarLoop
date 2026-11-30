
import { useEffect, useState } from "react";
import "../styles/Library.css";
import { ExternalLink, Trash2 } from "lucide-react";

import EmptyState from "../components/EmptyState";
import ErrorMessage from "../components/ErrorMessage";

import {
    getSavedPapers,
    deletePaper,
} from "../services/libraryService";

function Library() {
    const [papers, setPapers] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    useEffect(() => {
        async function loadPapers() {
            try {
                const saved = await getSavedPapers();
                setPapers(saved);
            } catch {
                setError("Unable to load your saved papers.");
            } finally {
                setLoading(false);
            }
        }

        loadPapers();
    }, []);

    async function handleDelete(id) {
        try {
            await deletePaper(id);
            setPapers((current) =>
                current.filter((paper) => paper.id !== id)
            );
        } catch {
            setError("Unable to delete this paper.");
        }
    }

    if (loading) {
        return <p>Loading your library...</p>;
    }

    return (
        <main className="library-page">
            <header className="page-header">
                <h1>My Library</h1>
                <p>Your saved research papers in one place.</p>
            </header>

            {error && <ErrorMessage message={error} />}

            {papers.length === 0 ? (
                <EmptyState />
            ) : (
                <div className="library-list">
                    {papers.map((paper) => (
                        <article className="library-card" key={paper.id}>
                            <div className="library-card-content">
                                <h3>{paper.title || "Untitled Research Paper"}</h3>

                                <p>
                                    {paper.abstract || "No abstract available."}
                                </p>

                                {paper.url && (
                                    <a
                                        href={paper.url}
                                        target="_blank"
                                        rel="noreferrer"
                                    >
                                        Open Paper <ExternalLink size={15} />
                                    </a>
                                )}
                            </div>

                            <button
                                type="button"
                                onClick={() => handleDelete(paper.id)}
                                aria-label="Delete saved paper"
                            >
                                <Trash2 size={18} />
                            </button>
                        </article>
                    ))}
                </div>
            )}
        </main>
    );
}

export default Library;
