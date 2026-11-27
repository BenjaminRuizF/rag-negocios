import { useState } from "react";
import type { DocumentOut } from "../../services/types";

interface TablaDocumentosProps {
  documentos: DocumentOut[];
  onVer: (documento: DocumentOut) => void;
  onBorrar: (documentId: string) => void;
  onAnadir: () => void;
}

const ESTADO_ETIQUETA: Record<DocumentOut["estado"], string> = {
  PENDING: "Pendiente",
  PROCESSING: "Procesando...",
  INDEXED: "Indexado",
  ERROR: "Error",
};

type Formato = "pdf" | "docx" | "md" | "txt";

function formatoDe(nombre: string): Formato | null {
  const punto = nombre.lastIndexOf(".");
  const ext = punto === -1 ? "" : nombre.slice(punto + 1).toLowerCase();
  return ext === "pdf" || ext === "docx" || ext === "md" || ext === "txt" ? ext : null;
}

const FORMATOS: Formato[] = ["pdf", "docx", "md", "txt"];

export function TablaDocumentos({ documentos, onVer, onBorrar, onAnadir }: TablaDocumentosProps) {
  const [filtro, setFiltro] = useState<Formato | "todos">("todos");

  const visibles = filtro === "todos" ? documentos : documentos.filter((doc) => formatoDe(doc.nombre) === filtro);

  return (
    <div className="documentos">
      <div className="documentos-header">
        <span>{documentos.length} documentos</span>
        <button type="button" className="btn-primario" onClick={onAnadir}>
          Añadir documentos
        </button>
      </div>

      <div className="filtro-pills">
        <button type="button" className={filtro === "todos" ? "activa" : ""} onClick={() => setFiltro("todos")}>
          Todos
        </button>
        {FORMATOS.map((formato) => (
          <button key={formato} type="button" className={filtro === formato ? "activa" : ""} onClick={() => setFiltro(formato)}>
            {formato.toUpperCase()}
          </button>
        ))}
      </div>

      <table className="tabla-documentos">
        <thead>
          <tr>
            <th>Formato</th>
            <th>Nombre</th>
            <th>Estado</th>
            <th>Acciones</th>
          </tr>
        </thead>
        <tbody>
          {visibles.map((doc) => (
            <tr key={doc.id} className={`documento-${doc.estado}`}>
              <td>
                <span className={`formato-insignia formato-${formatoDe(doc.nombre) ?? "otro"}`}>
                  {(formatoDe(doc.nombre) ?? "?").toUpperCase()}
                </span>
              </td>
              <td>{doc.nombre}</td>
              <td>
                <span className="documento-estado">{ESTADO_ETIQUETA[doc.estado]}</span>
                {doc.detalle_error !== null && <span className="error-mensaje">{doc.detalle_error}</span>}
              </td>
              <td className="acciones">
                <button type="button" className="enlace" onClick={() => onVer(doc)}>
                  Ver
                </button>
                <button type="button" className="enlace-peligro" onClick={() => onBorrar(doc.id)}>
                  Borrar
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
