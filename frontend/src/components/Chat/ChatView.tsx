import { useState } from "react";
import { AccesoDenegadoError, streamChat } from "../../services/api";
import type { Afirmacion, Fragmento, MetricsPayload, Sesion } from "../../services/types";
import { DocumentosPanel } from "../Documentos/DocumentosPanel";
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

interface ChatViewProps {
  sesion: Sesion;
  onAccesoDenegado: () => void;
}

export function ChatView({ sesion, onAccesoDenegado }: ChatViewProps) {
  const workspaceId = sesion.workspace.id;
  const [pregunta, setPregunta] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [enviando, setEnviando] = useState(false);

  function updateExchange(index: number, updater: (exchange: Exchange) => Exchange) {
    setExchanges((prev) => prev.map((exchange, i) => (i === index ? updater(exchange) : exchange)));
  }

  async function enviarPregunta(event: React.FormEvent) {
    event.preventDefault();
    const preguntaActual = pregunta.trim();
    if (preguntaActual === "" || enviando) {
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
      for await (const chatEvent of streamChat(workspaceId, sesion.clave, preguntaActual)) {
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
      if (err instanceof AccesoDenegadoError) {
        onAccesoDenegado();
        return;
      }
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
      <DocumentosPanel workspaceId={workspaceId} clave={sesion.clave} onAccesoDenegado={onAccesoDenegado} />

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
          disabled={enviando}
        />
        <button type="submit" disabled={enviando || pregunta.trim() === ""}>
          Enviar
        </button>
      </form>
    </div>
  );
}
