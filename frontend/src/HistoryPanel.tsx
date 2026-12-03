import { useEffect, useState } from "react";
import { errorMessage, requestJson } from "./api";

interface HistoryItem {
  id: number;
  command: string;
  success: boolean;
  output: string;
  created_at: string;
}

const PAGE_SIZE = 8;

export default function HistoryPanel({ apiUrl, disabled }: { apiUrl: string; disabled: boolean }) {
  const [items, setItems] = useState<HistoryItem[]>([]);
  const [cursors, setCursors] = useState<(number | null)[]>([null]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [retry, setRetry] = useState(0);
  const cursor = cursors[cursors.length - 1];

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({ limit: String(PAGE_SIZE + 1) });
    if (cursor !== null) params.set("before_id", String(cursor));
    setLoading(true);
    setError(null);
    requestJson<HistoryItem[]>(`${apiUrl}/api/history?${params}`, { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) setItems(data);
      })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) setError(errorMessage(err));
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [apiUrl, cursor, retry]);

  return (
    <section className="card" aria-busy={loading}>
      <h2>Historial de Ejecuciones</h2>
      {error ? (
        <div className="error-box" role="alert">
          <p>{error}</p>
          <button className="chip" onClick={() => setRetry((value) => value + 1)} disabled={disabled}>
            Reintentar historial
          </button>
        </div>
      ) : loading ? (
        <p className="muted">Cargando historial…</p>
      ) : items.length === 0 ? (
        <p className="muted">Sin ejecuciones en esta página.</p>
      ) : (
        <ul className="list">
          {items.slice(0, PAGE_SIZE).map((item) => (
            <li key={item.id} className={item.success ? "hist-ok" : "hist-err"}>
              <code>{item.command}</code>
              <small>{item.output}</small>
              <time className="muted" dateTime={item.created_at}>
                {new Date(item.created_at).toLocaleString()}
              </time>
            </li>
          ))}
        </ul>
      )}
      <div className="history-pagination">
        <button className="chip" disabled={loading || disabled || cursors.length === 1}
          onClick={() => setCursors((pages) => pages.slice(0, -1))}>
          Anterior
        </button>
        <span className="muted">Página {cursors.length}</span>
        <button className="chip" disabled={loading || disabled || !!error || items.length <= PAGE_SIZE}
          onClick={() => setCursors((pages) => [...pages, items[PAGE_SIZE - 1].id])}>
          Siguiente
        </button>
      </div>
    </section>
  );
}
