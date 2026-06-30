import { useEffect, useState } from "react";

import { config } from "../config";

interface SourceRow {
  source_name: string;
  source_type?: string;
  chunks?: number;
}

interface SourcesResponse {
  collection: string;
  total_chunks: number;
  sources: SourceRow[];
}

export default function SourcesPage({ productName }: { productName: string }) {
  const [data, setData] = useState<SourcesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let alive = true;
    fetch(`${config.apiBaseUrl}/sources`, { headers: { Accept: "application/json" } })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d: SourcesResponse) => alive && setData(d))
      .catch((e) => alive && setError(String(e)))
      .finally(() => alive && setLoading(false));
    return () => {
      alive = false;
    };
  }, []);

  return (
    <div className="sources-page">
      <header className="page-title-row">
        <div>
          <h1 className="page-h1">Sources</h1>
          <p className="page-h1-sub">Documentation indexed by {productName}</p>
        </div>
      </header>

      {loading && <p className="muted-note">Loading sources…</p>}

      {!loading && error && (
        <div className="info-card">
          <h3>Backend not reachable</h3>
          <p>
            Could not load sources ({error}). Start the backend and ingest documents, then refresh:
          </p>
          <pre className="code-block">
{`cd backend
uvicorn app.main:app --reload --port 8000
python scripts/seed_demo.py --reset`}
          </pre>
        </div>
      )}

      {!loading && data && (
        <>
          <div className="sources-summary">
            <div className="summary-pill">
              <span className="summary-num">{data.sources.length}</span> sources
            </div>
            <div className="summary-pill">
              <span className="summary-num">{data.total_chunks}</span> chunks
            </div>
            <div className="summary-pill subtle">collection: {data.collection}</div>
          </div>

          {data.sources.length === 0 ? (
            <div className="info-card">
              <h3>No sources ingested yet</h3>
              <p>Add documentation (PDF, docs site, or OpenAPI spec) to get started:</p>
              <pre className="code-block">
{`cd backend
python scripts/seed_demo.py --reset           # bundled demo data
# or your own:
python scripts/ingest_cli.py --pdf manual.pdf \\
  --web https://docs.you.com/sitemap.xml \\
  --openapi https://api.you.com/openapi.json`}
              </pre>
            </div>
          ) : (
            <ul className="sources-grid">
              {data.sources.map((s) => (
                <li className="source-card" key={s.source_name}>
                  <div className="source-card-top">
                    <span className="source-card-name">{s.source_name}</span>
                    {s.source_type && (
                      <span className={`source-tag tag-${s.source_type}`}>{s.source_type}</span>
                    )}
                  </div>
                  <span className="source-card-chunks">{s.chunks ?? 0} chunks</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
