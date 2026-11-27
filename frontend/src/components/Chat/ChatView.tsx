import { useCallback, useEffect, useState } from "react";
import { AccesoDenegadoError, listDocuments, streamChat } from "../../services/api";
import type { Afirmacion, Fragmento, MetricsPayload, Sesion } from "../../services/types";
import { DocumentosPanel } from "../Documentos/DocumentosPanel";
import { FuentePanel } from "../Sources/FuentePanel";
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

const PREGUNTAS_EJEMPLO = [
  "¿Cuáles son vuestros horarios?",
  "¿Qué precios tenéis?",
  "¿Puedo cancelar o cambiar mi plan?",
];

type Pestana = "chat" | "documentos";

export function ChatView({ sesion, onAccesoDenegado }: ChatViewProps) {
  const workspaceId = sesion.workspace.id;
  const [pestana, setPestana] = useState<Pestana>("chat");
  const [pregunta, setPregunta] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [enviando, setEnviando] = useState(false);
  const [numDocumentos, setNumDocumentos] = useState<number | null>(null);
  const [fuenteSeleccionada, setFuenteSeleccionada] = useState<{ fragmento: Fragmento; numero: number } | null>(null);
  const [documentoAAbrir, setDocumentoAAbrir] = useState<string | null>(null);

  useEffect(() => {
    listDocuments(workspaceId, sesion.clave)
      .then((lista) => setNumDocumentos(lista.length))
      .catch(() => setNumDocumentos(null));
  }, [workspaceId, sesion.clave]);

  function updateExchange(index: number, updater: (exchange: Exchange) => Exchange) {
    setExchanges((prev) => prev.map((exchange, i) => (i === index ? updater(exchange) : exchange)));
  }

  async function enviar(preguntaEnviada: string) {
    if (preguntaEnviada.trim() === "" || enviando) {
      return;
    }

    const index = exchanges.length;
    setPregunta("");
    setEnviando(true);
    setExchanges((prev) => [
      ...prev,
      {
        pregunta: preguntaEnviada,
        estado: "loading",
        respuesta: "",
        afirmaciones: [],
        fragmentos: [],
        metrics: null,
        errorMessage: null,
      },
    ]);

    try {
      for await (const chatEvent of streamChat(workspaceId, sesion.clave, preguntaEnviada)) {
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

  function nuevaConversacion() {
    setExchanges([]);
    setFuenteSeleccionada(null);
  }

  function abrirDocumento(fichero: string) {
    setDocumentoAAbrir(fichero);
    setPestana("documentos");
  }

  const onDocumentoAbierto = useCallback(() => setDocumentoAAbrir(null), []);

  return (
    <div className="chat-view">
      <nav className="pestanas">
        <button type="button" className={pestana === "chat" ? "activa" : ""} onClick={() => setPestana("chat")}>
          Chat
        </button>
        <button
          type="button"
          className={pestana === "documentos" ? "activa" : ""}
          onClick={() => setPestana("documentos")}
        >
          Documentos
        </button>
      </nav>

      {pestana === "documentos" ? (
        <DocumentosPanel
          workspaceId={workspaceId}
          clave={sesion.clave}
          onAccesoDenegado={onAccesoDenegado}
          documentoAAbrir={documentoAAbrir}
          onDocumentoAbierto={onDocumentoAbierto}
        />
      ) : (
        <div className="chat-layout">
          <div className="chat-columna">
            {exchanges.length === 0 ? (
              <div className="chat-vacio">
                <h2>¿Qué necesitas saber?</h2>
                <p className="campo-ayuda">
                  Las respuestas salen {numDocumentos !== null && `de los ${numDocumentos} documentos `}de este
                  negocio y puedes comprobar el fragmento de origen.
                </p>
                <ul className="preguntas-ejemplo">
                  {PREGUNTAS_EJEMPLO.map((ejemplo) => (
                    <li key={ejemplo}>
                      <button type="button" onClick={() => enviar(ejemplo)} disabled={enviando}>
                        {ejemplo}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            ) : (
              <>
                <div className="chat-columna-header">
                  <button type="button" className="enlace" onClick={nuevaConversacion}>
                    Nueva conversación
                  </button>
                </div>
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
                        <SourcesPanel
                          afirmaciones={exchange.afirmaciones}
                          fragmentos={exchange.fragmentos}
                          onSeleccionarFuente={(fragmento, numero) => setFuenteSeleccionada({ fragmento, numero })}
                        />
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
              </>
            )}

            <form
              onSubmit={(e) => {
                e.preventDefault();
                enviar(pregunta);
              }}
              className="chat-form"
            >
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

          <FuentePanel seleccion={fuenteSeleccionada} onAbrirDocumento={abrirDocumento} />
        </div>
      )}
    </div>
  );
}
