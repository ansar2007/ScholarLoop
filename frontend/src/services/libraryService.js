
const STORAGE_KEY = 'scholarloop_saved_papers';

function readSavedPapers() {
    try {
        const stored = localStorage.getItem(STORAGE_KEY);
        return stored ? JSON.parse(stored) : [];
    } catch {
        return [];
    }
}

function writeSavedPapers(papers) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(papers));
}

export async function getSavedPapers() {
    return readSavedPapers();
}

export async function savePaper(paper) {
    const newPaper = {
        ...paper,
        id: paper.id || Date.now().toString(),
        savedAt: new Date().toISOString(),
    };

    const savedPapers = readSavedPapers();

    const updatedPapers = [
        newPaper,
        ...savedPapers.filter((item) => item.id !== newPaper.id),
    ];

    writeSavedPapers(updatedPapers);

    return newPaper;
}

export async function getPaperById(id) {
    const savedPapers = readSavedPapers();

    return savedPapers.find((paper) => paper.id === id) || null;
}

export async function deletePaper(id) {
    const savedPapers = readSavedPapers();

    const updatedPapers = savedPapers.filter(
        (paper) => paper.id !== id
    );

    writeSavedPapers(updatedPapers);

    return true;
}
