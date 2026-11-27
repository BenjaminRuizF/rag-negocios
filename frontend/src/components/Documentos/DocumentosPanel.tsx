import { useCallback, useEffect, useState } from "react";
import { AccesoDenegadoError, deleteDocument, listDocuments } from "../../services/api";
import type { DocumentOut } from "../../services/types";
import { DocumentoPreview } from "./DocumentoPreview";
import { SubirDocumentos } from "./SubirDocumentos";
import { TablaDocumentos } from "./TablaDocumentos";

interface DocumentosPanelProps {
  workspaceId: string;
  clave: string;
  onAccesoDenegado: () => void;
  /** Filename to open directly in the preview (from "Abrir documento" in
   * the chat's source panel); consumed once via onDocumentoAbierto. */
  documentoAAbrir: string | null;
  onDocumentoAbierto: () => void;
}

type Vista = "lista" | "ver" | "subir";

export function DocumentosPanel({ workspaceId, clave, onAccesoDenegado, documentoAAbrir, onDocumentoAbierto }: DocumentosPanelProps) {
  const [documentos, setDocumentos] = useState<DocumentOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [vista, setVista] = useState<Vista>("lista");
  const [documentoActivo, setDocumentoActivo] = useState<DocumentOut | null>(null);

  const manejarError = useCallback(
    (err: unknown, fallback: string) => {
      if (err instanceof AccesoDenegadoError) {
        onAccesoDenegado();
        return;
      }
      setError(err instanceof Error ? err.message : fallback);
    },
    [onAccesoDenegado],
  );

  const cargarDocumentos = useCallback(() => {
    listDocuments(workspaceId, clave)
      .then((lista) => {
        setDocumentos(lista);
        setError(null);
      })
      .catch((err: unknown) => manejarError(err, "No se pudo cargar los documentos."));
  }, [workspaceId, clave, manejarError]);

  useEffect(cargarDocumentos, [cargarDocumentos]);

  useEffect(() => {
    // Waits for the list to actually load before giving up on a match:
    // right after switching tabs, `documentos` is still [] from the
    // previous mount, and consuming the signal then would drop it.
    if (documentoAAbrir === null || documentos.length === 0) return;
    const doc = documentos.find((d) => d.nombre === documentoAAbrir);
    if (doc) {
      setDocumentoActivo(doc);
      setVista("ver");
    }
    onDocumentoAbierto();
  }, [documentoAAbrir, documentos, onDocumentoAbierto]);

  async function handleDelete(documentId: string) {
    try {
      await deleteDocument(workspaceId, clave, documentId);
      cargarDocumentos();
    } catch (err) {
      manejarError(err, "No se pudo borrar el documento.");
    }
  }

  if (vista === "subir") {
    return (
      <SubirDocumentos
        workspaceId={workspaceId}
        clave={clave}
        onAccesoDenegado={onAccesoDenegado}
        onDocumentoSubido={cargarDocumentos}
        onVolver={() => {
          cargarDocumentos();
          setVista("lista");
        }}
      />
    );
  }

  if (vista === "ver" && documentoActivo !== null) {
    return (
      <div className="maestro-detalle">
        <div className="maestro-lista">
          <button type="button" className="enlace" onClick={() => setVista("lista")}>
            Volver a la lista
          </button>
          <ul>
            {documentos.map((doc) => (
              <li key={doc.id} className={doc.id === documentoActivo.id ? "activo" : ""}>
                <button type="button" onClick={() => setDocumentoActivo(doc)}>
                  {doc.nombre}
                </button>
              </li>
            ))}
          </ul>
        </div>
        <DocumentoPreview workspaceId={workspaceId} clave={clave} documento={documentoActivo} onAccesoDenegado={onAccesoDenegado} />
      </div>
    );
  }

  return (
    <div>
      {error !== null && <p className="error-mensaje">{error}</p>}
      <TablaDocumentos
        documentos={documentos}
        onVer={(doc) => {
          setDocumentoActivo(doc);
          setVista("ver");
        }}
        onBorrar={handleDelete}
        onAnadir={() => setVista("subir")}
      />
    </div>
  );
}
