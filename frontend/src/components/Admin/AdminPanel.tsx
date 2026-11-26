import { useEffect, useState } from "react";
import { createWorkspace, deleteDocument, listDocuments, uploadDocument } from "../../services/api";
import type { DocumentOut, Workspace } from "../../services/types";

interface AdminPanelProps {
  workspaceId: string;
  onWorkspaceCreated: (workspace: Workspace) => void;
}

const ESTADO_ETIQUETA: Record<DocumentOut["estado"], string> = {
  PENDING: "Pendiente",
  PROCESSING: "Procesando...",
  INDEXED: "Indexado",
  ERROR: "Error",
};

export function AdminPanel({ workspaceId, onWorkspaceCreated }: AdminPanelProps) {
  const [documentos, setDocumentos] = useState<DocumentOut[]>([]);
  const [documentosError, setDocumentosError] = useState<string | null>(null);
  const [subiendo, setSubiendo] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const [nuevoId, setNuevoId] = useState("");
  const [nuevoNombre, setNuevoNombre] = useState("");
  const [creando, setCreando] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);

  function cargarDocumentos() {
    if (workspaceId === "") return;
    listDocuments(workspaceId)
      .then((lista) => {
        setDocumentos(lista);
        setDocumentosError(null);
      })
      .catch((err: unknown) => {
        setDocumentosError(err instanceof Error ? err.message : "No se pudo cargar los documentos.");
      });
  }

  useEffect(cargarDocumentos, [workspaceId]);

  async function handleUpload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || workspaceId === "") return;

    setSubiendo(true);
    setUploadError(null);
    try {
      await uploadDocument(workspaceId, file);
      cargarDocumentos();
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "No se pudo subir el documento.");
    } finally {
      setSubiendo(false);
    }
  }

  async function handleDelete(documentId: string) {
    if (workspaceId === "") return;
    try {
      await deleteDocument(workspaceId, documentId);
      cargarDocumentos();
    } catch (err) {
      setDocumentosError(err instanceof Error ? err.message : "No se pudo borrar el documento.");
    }
  }

  async function handleCreateWorkspace(event: React.FormEvent) {
    event.preventDefault();
    if (nuevoId.trim() === "" || nuevoNombre.trim() === "" || creando) return;

    setCreando(true);
    setCreateError(null);
    try {
      const workspace = await createWorkspace(nuevoId.trim(), nuevoNombre.trim());
      setNuevoId("");
      setNuevoNombre("");
      onWorkspaceCreated(workspace);
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : "No se pudo crear el negocio.");
    } finally {
      setCreando(false);
    }
  }

  return (
    <div className="admin-panel">
      <details>
        <summary>Crear un negocio nuevo</summary>
        <form onSubmit={handleCreateWorkspace} className="admin-form">
          <input
            type="text"
            value={nuevoId}
            onChange={(e) => setNuevoId(e.target.value)}
            placeholder="id (minusculas, numeros y guiones)"
            disabled={creando}
          />
          <input
            type="text"
            value={nuevoNombre}
            onChange={(e) => setNuevoNombre(e.target.value)}
            placeholder="Nombre a mostrar"
            disabled={creando}
          />
          <button type="submit" disabled={creando || nuevoId.trim() === "" || nuevoNombre.trim() === ""}>
            Crear
          </button>
        </form>
        {createError !== null && <p className="error-mensaje">{createError}</p>}
      </details>

      <div className="documentos">
        <div className="documentos-header">
          <span>Documentos de este negocio</span>
          <label className="subir-documento">
            {subiendo ? "Subiendo..." : "Subir documento"}
            <input
              type="file"
              accept=".pdf,.docx,.txt,.md"
              onChange={handleUpload}
              disabled={subiendo || workspaceId === ""}
            />
          </label>
        </div>
        {uploadError !== null && <p className="error-mensaje">{uploadError}</p>}
        {documentosError !== null ? (
          <p className="error-mensaje">{documentosError}</p>
        ) : (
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
        )}
      </div>
    </div>
  );
}
