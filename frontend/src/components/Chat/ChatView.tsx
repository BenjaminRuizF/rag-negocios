import { useEffect, useState } from "react";
import { listWorkspaces, streamChat } from "../../services/api";
import type { Afirmacion, Fragmento, MetricsPayload, Workspace } from "../../services/types";
import { AdminPanel } from "../Admin/AdminPanel";
import { SourcesPanel } from "../Sources/SourcesPanel";

type EstadoExchange = "loading" | "ok" | "sin_informacion" | "error";

interface Exchange {
  pregunta: string;
  estado: EstadoExchange;
  respuesta: string;
  afirmaciones: Afirmacion[];
  fragmentos: Fragmento[];
  metrics: MetricsPayload | null;
  errorMessage: string | null;
}

export function ChatView() {
  const [workspaces, setWorkspaces] = useState<Workspace[] | null>(null);
  const [workspacesError, setWorkspacesError] = useState<string | null>(null);
  const [workspaceId, setWorkspaceId] = useState("");

  useEffect(() => {
    listWorkspaces()
      .then((lista) => {
        setWorkspaces(lista);
        if (lista.length > 0) {
          setWorkspaceId(lista[0].id);
        }
      })
      .catch((err: unknown) => {
        setWorkspacesError(err instanceof Error ? err.message : "No se pudo cargar la lista de negocios.");
      });
  }, []);

  function handleWorkspaceCreated(workspace: Workspace) {
    setWorkspaces((prev) => [...(prev ?? []), workspace]);
    setWorkspaceId(workspace.id);
  }

  const [pregunta, setPregunta] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [enviando, setEnviando] = useState(false);

  function updateExchange(index: number, updater: (exchange: Exchange) => Exchange) {
    setExchanges((prev) => prev.map((exchange, i) => (i === index ? updater(exchange) : exchange)));
  }

  async function enviarPregunta(event: React.FormEvent) {
    event.preventDefault();
    const preguntaActual = pregunta.trim();
    if (preguntaActual === "" || enviando || workspaceId === "") {
      return;
    }

    const index = exchanges.length;
    setPregunta("");
    setEnviando(true);
    setExchanges((prev) => [
      ...prev,
      {
        pregunta: preguntaActual,
        estado: "loading",
        respuesta: "",
        afirmaciones: [],
        fragmentos: [],
        metrics: null,
        errorMessage: null,
      },
    ]);

    try {
      for await (const chatEvent of streamChat(workspaceId, preguntaActual)) {
        if (chatEvent.event === "token") {
          updateExchange(index, (exchange) => ({
            ...exchange,
            respuesta: exchange.respuesta ? `${exchange.respuesta} ${chatEvent.data.text}` : chatEvent.data.text,
          }));
        } else if (chatEvent.event === "sources") {
          updateExchange(index, (exchange) => ({
            ...exchange,
            afirmaciones: chatEvent.data.afirmaciones,
            fragmentos: chatEvent.data.fragmentos,
          }));
        } else if (chatEvent.event === "metrics") {
          updateExchange(index, (exchange) => ({ ...exchange, metrics: chatEvent.data }));
        } else if (chatEvent.event === "result") {
          updateExchange(index, (exchange) => ({ ...exchange, estado: "sin_informacion", respuesta: chatEvent.data.message }));
        } else if (chatEvent.event === "error") {
          updateExchange(index, (exchange) => ({ ...exchange, estado: "error", errorMessage: chatEvent.data.message }));
        } else if (chatEvent.event === "done") {
          updateExchange(index, (exchange) => (exchange.estado === "loading" ? { ...exchange, estado: "ok" } : exchange));
        }
      }
    } catch (err) {
      updateExchange(index, (exchange) => ({
        ...exchange,
        estado: "error",
        errorMessage: err instanceof Error ? err.message : "Error desconocido.",
      }));
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="chat-view">
      <div className="workspace-selector">
        <label htmlFor="workspace">Negocio:</label>
        {workspacesError !== null ? (
          <span className="error-mensaje">{workspacesError}</span>
        ) : workspaces === null ? (
          <span className="cargando">Cargando negocios...</span>
        ) : workspaces.length === 0 ? (
          <span className="error-mensaje">No hay negocios configurados.</span>
        ) : (
          <select
            id="workspace"
            value={workspaceId}
            onChange={(e) => setWorkspaceId(e.target.value)}
            disabled={enviando}
          >
            {workspaces.map((workspace) => (
              <option key={workspace.id} value={workspace.id}>
                {workspace.nombre}
              </option>
            ))}
          </select>
        )}
      </div>

      <AdminPanel workspaceId={workspaceId} onWorkspaceCreated={handleWorkspaceCreated} />

      <div className="exchanges">
        {exchanges.map((exchange, i) => (
          <div key={i} className={`exchange exchange-${exchange.estado}`}>
            <p className="pregunta">{exchange.pregunta}</p>
            {exchange.estado === "loading" && exchange.respuesta === "" && <p className="cargando">Pensando...</p>}
            {exchange.estado === "error" ? (
              <p className="error-mensaje">{exchange.errorMessage}</p>
            ) : (
              <p className="respuesta">{exchange.respuesta}</p>
            )}
            {exchange.estado === "ok" && (
              <SourcesPanel afirmaciones={exchange.afirmaciones} fragmentos={exchange.fragmentos} />
            )}
            {exchange.estado === "ok" && exchange.metrics && (
              <p className="metrics">
                {exchange.metrics.provider} / {exchange.metrics.model}
                {exchange.metrics.latency_ms !== null && ` · ${Math.round(exchange.metrics.latency_ms)} ms`}
              </p>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={enviarPregunta} className="chat-form">
        <input
          type="text"
          value={pregunta}
          onChange={(e) => setPregunta(e.target.value)}
          placeholder="Escribe tu pregunta..."
          disabled={enviando || workspaceId === ""}
        />
        <button type="submit" disabled={enviando || workspaceId === "" || pregunta.trim() === ""}>
          Enviar
        </button>
      </form>
    </div>
  );
}
