import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, errorMessage, requestJson } from "./api";
import HistoryPanel from "./HistoryPanel";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

interface Device {
  name: string;
  type: string;
  state: string | number;
  allowed_ops: string[];
}

interface IRItem {
  op: string;
  args: (string | number)[];
  texto: string;
}

interface ExecuteResponse {
  success: boolean;
  error_type: string | null;
  error_message: string | null;
  tokens?: string[];
  ast?: Record<string, unknown>;
  semantic_actions?: Record<string, unknown>[];
  ir_initial?: IRItem[];
  ir_optimized?: IRItem[];
  optimizations?: string[];
  results?: string[];
  devices: Device[];
}

interface NotificationItem {
  id: number;
  message: string;
  created_at: string;
}

const EXAMPLES = [
  {
    label: "Control básico",
    code: "ENCENDER luz_sala\nABRIR puerta_principal\nDESACTIVAR alarma1",
  },
  {
    label: "Condicional temperatura",
    code: "SI temperatura > 30 ENTONCES ENCENDER ventilador1",
  },
  {
    label: "Optimizaciones IR",
    code: "ENCENDER luz_sala\nENCENDER luz_sala\nENCENDER ventilador1\nAPAGAR ventilador1",
  },
  {
    label: "Notificar y Correo",
    code: 'NOTIFICAR "Alerta de prueba"\nENVIAR CORREO A "casa@ejemplo.com" MENSAJE "Sistema activo"',
  },
  {
    label: "Error semántico",
    code: "ENCENDER alarma1",
  },
];

export default function App() {
  const [devices, setDevices] = useState<Device[]>([]);
  const [historyVersion, setHistoryVersion] = useState(0);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [code, setCode] = useState("ENCENDER luz_sala");
  const [response, setResponse] = useState<ExecuteResponse | null>(null);
  const [activeTab, setActiveTab] = useState<"resumen" | "tokens" | "ast" | "semantica" | "ir">("resumen");
  const [loading, setLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(true);
  const [savingSensor, setSavingSensor] = useState<string | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [sensorError, setSensorError] = useState<string | null>(null);
  const operationPending = useRef(false);
  const refreshId = useRef(0);
  const busy = loading || refreshing || savingSensor !== null;

  const fetchAll = useCallback(async (signal?: AbortSignal) => {
    const id = ++refreshId.current;
    setRefreshing(true);
    setLoadError(null);
    try {
      const [nextDevices, nextNotifications] = await Promise.all([
        requestJson<Device[]>(`${API_URL}/api/devices`, { signal }),
        requestJson<NotificationItem[]>(`${API_URL}/api/notifications`, { signal }),
      ]);
      if (!signal?.aborted && id === refreshId.current) {
        setDevices(nextDevices);
        setNotifications(nextNotifications);
      }
    } catch (err) {
      if (!signal?.aborted && id === refreshId.current) setLoadError(errorMessage(err));
    } finally {
      if (!signal?.aborted && id === refreshId.current) setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void fetchAll(controller.signal);
    return () => controller.abort();
  }, [fetchAll]);

  const handleRefresh = () => {
    setSensorError(null);
    setHistoryVersion((version) => version + 1);
    void fetchAll();
  };

  const handleExecute = async () => {
    if (!code.trim() || operationPending.current) return;
    operationPending.current = true;
    setLoading(true);
    setResponse(null);
    setActiveTab("resumen");
    try {
      const data = await requestJson<ExecuteResponse>(`${API_URL}/api/execute`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ code }),
      });
      setResponse(data);
      if (data.devices) setDevices(data.devices);
    } catch (err) {
      setResponse({
        success: false,
        error_type: err instanceof ApiError ? "RequestError" : "ConnectionError",
        error_message: errorMessage(err),
        devices,
      });
    } finally {
      setHistoryVersion((version) => version + 1);
      await fetchAll();
      operationPending.current = false;
      setLoading(false);
    }
  };

  const handleSensorChange = async (name: string, value: number) => {
    if (operationPending.current) return;
    operationPending.current = true;
    setSavingSensor(name);
    setSensorError(null);
    try {
      await requestJson(`${API_URL}/api/devices/${encodeURIComponent(name)}/sensor`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ value }),
      });
    } catch (err) {
      setSensorError(errorMessage(err));
    } finally {
      await fetchAll();
      operationPending.current = false;
      setSavingSensor(null);
    }
  };

  const isPositiveState = (state: string | number) =>
    state === "ENCENDIDO" || state === "ABIERTA" || state === "ACTIVADA";

  return (
    <div className="container">
      <header className="header">
        <div>
          <h1>SmartHome · CommandFlow</h1>
          <p>Centro de control y compilador de instrucciones en tiempo real</p>
        </div>
        <a
          className="mailpit-link"
          href="http://localhost:8025"
          target="_blank"
          rel="noreferrer"
        >
          Abrir Mailpit (Correos) ↗
        </a>
      </header>

      <div className="status-actions">
        <button className="chip" onClick={handleRefresh} disabled={busy}>
          {refreshing ? "Actualizando…" : "Actualizar panel"}
        </button>
        {savingSensor && <span role="status">Guardando {savingSensor}…</span>}
      </div>
      {loadError && <div className="error-box" role="alert">{loadError}</div>}
      {sensorError && sensorError !== loadError && (
        <div className="error-box" role="alert">{sensorError}</div>
      )}

      {/* Panel visual de dispositivos */}
      <section className="card">
        <h2>Panel de Dispositivos y Sensores</h2>
        <div className="devices-grid">
          {devices.map((dev) => {
            const active = isPositiveState(dev.state);
            return (
              <div
                key={dev.name}
                className={`device-card ${
                  dev.type === "SENSOR" ? "sensor" : active ? "on" : "off"
                }`}
              >
                <div className="device-header">
                  <span className="device-name">{dev.name}</span>
                  <span className="device-type">{dev.type}</span>
                </div>
                <div className="device-state">
                  {dev.type === "SENSOR" ? `${dev.state} °C` : dev.state}
                </div>
                {dev.type === "SENSOR" ? (
                  <input
                    type="range"
                    min={10}
                    max={45}
                    aria-label={`Temperatura de ${dev.name}`}
                    disabled={busy}
                    value={Number(dev.state)}
                    onChange={(e) => handleSensorChange(dev.name, Number(e.target.value))}
                  />
                ) : (
                  <small className="ops">
                    Ops: {dev.allowed_ops.join(", ")}
                  </small>
                )}
              </div>
            );
          })}
        </div>
      </section>

      {/* Consola + Resultado */}
      <div className="main-grid">
        <section className="card">
          <h2>Consola de Instrucciones</h2>
          <p className="muted">Las condiciones SI se evalúan al ejecutar las instrucciones.</p>
          <div className="examples">
            {EXAMPLES.map((ex) => (
              <button
                key={ex.label}
                className="chip"
                onClick={() => setCode(ex.code)}
              >
                {ex.label}
              </button>
            ))}
          </div>
          <textarea
            className="console-input"
            rows={6}
            value={code}
            onChange={(e) => setCode(e.target.value)}
            placeholder="Escribe una o varias instrucciones (una por línea)..."
          />
          <button
            className="btn-execute"
            onClick={handleExecute}
            disabled={busy || !code.trim()}
          >
            {loading ? "Ejecutando..." : "▶ EJECUTAR INSTRUCCIONES"}
          </button>
        </section>

        <section className="card">
          <h2>Salida y Pipeline del Compilador</h2>
          {!response ? (
            <p className="muted" role="status">
              {loading ? "Ejecutando instrucciones…" : "Ejecuta una instrucción para ver el análisis completo."}
            </p>
          ) : !response.results ? (
            <div className="error-box" role="alert">
              <strong>{response.error_type}</strong>
              <p>{response.error_message}</p>
            </div>
          ) : (
            <>
              {!response.success && (
                <div className="error-box" role="alert">{response.error_message}</div>
              )}
              <div className="tabs">
                <button
                  className={activeTab === "resumen" ? "tab active" : "tab"}
                  onClick={() => setActiveTab("resumen")}
                >
                  Resultado
                </button>
                <button
                  className={activeTab === "tokens" ? "tab active" : "tab"}
                  onClick={() => setActiveTab("tokens")}
                >
                  Tokens
                </button>
                <button
                  className={activeTab === "ast" ? "tab active" : "tab"}
                  onClick={() => setActiveTab("ast")}
                >
                  AST
                </button>
                <button
                  className={activeTab === "semantica" ? "tab active" : "tab"}
                  onClick={() => setActiveTab("semantica")}
                >
                  Semántica
                </button>
                <button
                  className={activeTab === "ir" ? "tab active" : "tab"}
                  onClick={() => setActiveTab("ir")}
                >
                  IR y Optimizador
                </button>
              </div>

              {activeTab === "resumen" && (
                <div className="output-box">
                  {response.success && <div className="badge-ok">Validación y ejecución exitosas</div>}
                  <ul>
                    {response.results?.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                  {response.optimizations && response.optimizations.length > 0 && (
                    <div className="opt-box">
                      <strong>Optimizaciones aplicadas:</strong>
                      <ul>
                        {response.optimizations.map((o, i) => (
                          <li key={i}>{o}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              {activeTab === "tokens" && (
                <pre className="code-box">{response.tokens?.join("\n")}</pre>
              )}

              {activeTab === "ast" && (
                <pre className="code-box">
                  {JSON.stringify(response.ast, null, 2)}
                </pre>
              )}

              {activeTab === "semantica" && (
                <pre className="code-box">
                  {JSON.stringify(response.semantic_actions, null, 2)}
                </pre>
              )}

              {activeTab === "ir" && (
                <div className="ir-compare">
                  <div>
                    <strong>IR Inicial</strong>
                    <pre className="code-box">
                      {response.ir_initial?.map((i) => i.texto).join("\n")}
                    </pre>
                  </div>
                  <div>
                    <strong>IR Optimizado</strong>
                    <pre className="code-box">
                      {response.ir_optimized?.map((i) => i.texto).join("\n")}
                    </pre>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </div>

      {/* Notificaciones e Historial */}
      <div className="main-grid">
        <section className="card">
          <h2>Notificaciones Registradas</h2>
          {notifications.length === 0 ? (
            <p className="muted">Sin notificaciones todavía.</p>
          ) : (
            <ul className="list">
              {notifications.map((n) => (
                <li key={n.id}>
                  <span>{n.message}</span>
                  <time className="muted" dateTime={n.created_at}>
                    {new Date(n.created_at).toLocaleString()}
                  </time>
                </li>
              ))}
            </ul>
          )}
        </section>

        <HistoryPanel key={historyVersion} apiUrl={API_URL} disabled={busy} />
      </div>
    </div>
  );
}
