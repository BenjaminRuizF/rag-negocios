import { useCallback, useEffect, useState } from "react";
import { AccesoDenegadoError, deleteDocument, listDocuments, uploadDocument } from "../../services/api";
import type { DocumentOut } from "../../services/types";

interface DocumentosPanelProps {
  workspaceId: string;
  clave: string;
  onAccesoDenegado: () => void;
}

const ESTADO_ETIQUETA: Record<DocumentOut["estado"], string> = {
  PENDING: "Pendiente",
  PROCESSING: "Procesando...",
  INDEXED: "Indexado",
  ERROR: "Error",
};

export function DocumentosPanel({ workspaceId, clave, onAccesoDenegado }: DocumentosPanelProps) {
  const [documentos, setDocumentos] = useState<DocumentOut[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [subiendo, setSubiendo] = useState(false);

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

  async function handleUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setSubiendo(true);
    setError(null);
    try {
      await uploadDocument(workspaceId, clave, file);
      cargarDocumentos();
    } catch (err) {
      manejarError(err, "No se pudo subir el documento.");
    } finally {
      setSubiendo(false);
    }
  }

  async function handleDelete(documentId: string) {
    try {
      await deleteDocument(workspaceId, clave, documentId);
      cargarDocumentos();
    } catch (err) {
      manejarError(err, "No se pudo borrar el documento.");
    }
  }

  return (
    <details className="admin-panel">
      <summary>Mis documentos ({documentos.length})</summary>
      <div className="documentos">
        <div className="documentos-header">
          <span>Documentos de este negocio</span>
          <label className="subir-documento">
            {subiendo ? "Subiendo..." : "Subir documento"}
            <input type="file" accept=".pdf,.docx,.txt,.md" onChange={handleUpload} disabled={subiendo} />
          </label>
        </div>
        {error !== null && <p className="error-mensaje">{error}</p>}
        <ul className="documentos-lista">
          {documentos.map((doc) => (
            <li key={doc.id} className={`documento-${doc.estado}`}>
              <span>{doc.nombre}</span>
              <span className="documento-estado">{ESTADO_ETIQUETA[doc.estado]}</span>
              {doc.detalle_error !== null && <span className="error-mensaje">{doc.detalle_error}</span>}
              <button type="button" onClick={() => handleDelete(doc.id)}>
                Borrar
              </button>
            </li>
          ))}
        </ul>
      </div>
    </details>
  );
}
