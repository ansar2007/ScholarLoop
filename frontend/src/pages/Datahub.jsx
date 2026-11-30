
import { useMemo, useRef, useState } from 'react'
import {
    Database,
    Upload,
    Search,
    FileText,
    Trash2,
    FileSpreadsheet,
    FileJson,
} from 'lucide-react'
import Sidebar from '../components/Sidebar'
import '../styles/DataHub.css'

export default function DataHub() {
    const [datasets, setDatasets] = useState([])
    const [search, setSearch] = useState('')
    const [category, setCategory] = useState('All')
    const fileInput = useRef(null)

    const handleUpload = (event) => {
        const files = Array.from(event.target.files || [])

        const newDatasets = files.map((file) => ({
            id: `${file.name}-${file.lastModified}`,
            name: file.name,
            size: (file.size / 1024).toFixed(1) + ' KB',
            type: file.name.split('.').pop().toUpperCase(),
            category: file.name.toLowerCase().endsWith('.csv')
                ? 'CSV'
                : file.name.toLowerCase().endsWith('.json')
                    ? 'JSON'
                    : 'Other',
        }))

        setDatasets((previous) => [...previous, ...newDatasets])
        event.target.value = ''
    }

    const removeDataset = (id) => {
        setDatasets((previous) =>
            previous.filter((dataset) => dataset.id !== id)
        )
    }

    const filteredDatasets = useMemo(() => {
        return datasets.filter((dataset) => {
            const matchesSearch = dataset.name
                .toLowerCase()
                .includes(search.toLowerCase())

            const matchesCategory =
                category === 'All' || dataset.category === category

            return matchesSearch && matchesCategory
        })
    }, [datasets, search, category])

    return (
        <div className="dashboard-layout">
            <Sidebar />

            <main className="dashboard-main datahub-page">
                <header className="datahub-header">
                    <span className="datahub-eyebrow">RESEARCH RESOURCES</span>
                    <h1>Data Hub</h1>
                    <p>Upload, organise and explore your research datasets.</p>
                </header>

                <section className="datahub-content">
                    <div className="datahub-upload-card">
                        <div className="datahub-upload-icon">
                            <Upload size={28} />
                        </div>

                        <h2>Upload your datasets</h2>
                        <p>
                            Add CSV, JSON or other research files to your workspace.
                        </p>

                        <input
                            ref={fileInput}
                            type="file"
                            multiple
                            accept=".csv,.json,.xlsx,.xls,.txt"
                            hidden
                            onChange={handleUpload}
                        />

                        <button
                            className="datahub-upload-button"
                            onClick={() => fileInput.current?.click()}
                        >
                            <Upload size={17} />
                            Upload Files
                        </button>

                        <span className="datahub-upload-note">
                            Supported: CSV, JSON, XLSX, XLS and TXT
                        </span>
                    </div>

                    <div className="datahub-stats">
                        <div className="datahub-stat-card">
                            <Database size={22} />
                            <div>
                                <strong>{datasets.length}</strong>
                                <span>Total Datasets</span>
                            </div>
                        </div>

                        <div className="datahub-stat-card">
                            <FileText size={22} />
                            <div>
                                <strong>
                                    {datasets.filter((item) => item.category === 'CSV').length}
                                </strong>
                                <span>CSV Files</span>
                            </div>
                        </div>

                        <div className="datahub-stat-card">
                            <FileJson size={22} />
                            <div>
                                <strong>
                                    {datasets.filter((item) => item.category === 'JSON').length}
                                </strong>
                                <span>JSON Files</span>
                            </div>
                        </div>
                    </div>

                    <section className="datahub-library">
                        <div className="datahub-library-heading">
                            <div>
                                <h2>Your Datasets</h2>
                                <p>Manage your uploaded research files.</p>
                            </div>
                            <span>{datasets.length} files</span>
                        </div>

                        <div className="datahub-toolbar">
                            <div className="datahub-search">
                                <Search size={18} />
                                <input
                                    placeholder="Search datasets..."
                                    value={search}
                                    onChange={(event) => setSearch(event.target.value)}
                                />
                            </div>

                            <select
                                value={category}
                                onChange={(event) => setCategory(event.target.value)}
                            >
                                <option value="All">All formats</option>
                                <option value="CSV">CSV</option>
                                <option value="JSON">JSON</option>
                                <option value="Other">Other</option>
                            </select>
                        </div>

                        <div className="datahub-dataset-list">
                            {filteredDatasets.length > 0 ? (
                                filteredDatasets.map((dataset) => (
                                    <article className="datahub-dataset" key={dataset.id}>
                                        <div className="datahub-file-icon">
                                            <FileSpreadsheet size={22} />
                                        </div>

                                        <div className="datahub-file-info">
                                            <strong>{dataset.name}</strong>
                                            <span>{dataset.type} · {dataset.size}</span>
                                        </div>

                                        <span className="datahub-format">
                                            {dataset.category}
                                        </span>

                                        <button
                                            className="datahub-delete"
                                            onClick={() => removeDataset(dataset.id)}
                                            aria-label={`Remove ${dataset.name}`}
                                            title="Remove dataset"
                                        >
                                            <Trash2 size={18} />
                                        </button>
                                    </article>
                                ))
                            ) : (
                                <div className="datahub-empty">
                                    <Database size={32} />
                                    <h3>
                                        {datasets.length === 0
                                            ? 'No datasets uploaded yet'
                                            : 'No matching datasets'}
                                    </h3>
                                    <p>
                                        {datasets.length === 0
                                            ? 'Upload your first research dataset to get started.'
                                            : 'Try another search term or file format.'}
                                    </p>
                                </div>
                            )}
                        </div>
                    </section>
                </section>
            </main>
        </div>
    )
}
