import { useEffect, useRef, useState } from "react";
import { renderAsync } from "docx-preview";
import { AccesoDenegadoError, getDocumentContent } from "../../services/api";
import type { DocumentOut } from "../../services/types";

interface DocumentoPreviewProps {
  workspaceId: string;
  clave: string;
  documento: DocumentOut;
  onAccesoDenegado: () => void;
}

type Extension = "pdf" | "docx" | "txt" | "md";

function extensionDe(nombre: string): Extension | null {
  const punto = nombre.lastIndexOf(".");
  const ext = punto === -1 ? "" : nombre.slice(punto + 1).toLowerCase();
  return ext === "pdf" || ext === "docx" || ext === "txt" || ext === "md" ? ext : null;
}

/** Renders one document's content inline: native PDF viewer, docx-preview
 * for Word files, plain text for TXT/MD, plus a "Descargar" link built
 * from the same blob (the content endpoint requires the access key, so a
 * plain <a href> to it would fail: the browser sends no auth header on a
 * normal navigation). */
export function DocumentoPreview({ workspaceId, clave, documento, onAccesoDenegado }: DocumentoPreviewProps) {
  const [error, setError] = useState<string | null>(null);
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [texto, setTexto] = useState<string | null>(null);
  const docxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let urlCreada: string | null = null;
    let cancelado = false;
    setError(null);
    setBlobUrl(null);
    setTexto(null);

    getDocumentContent(workspaceId, clave, documento.id)
      .then(async (blob) => {
        if (cancelado) return;
        urlCreada = URL.createObjectURL(blob);
        setBlobUrl(urlCreada);

        const extension = extensionDe(documento.nombre);
        if (extension === "txt" || extension === "md") {
          setTexto(await blob.text());
        } else if (extension === "docx" && docxRef.current) {
          await renderAsync(blob, docxRef.current);
        }
      })
      .catch((err: unknown) => {
        if (cancelado) return;
        if (err instanceof AccesoDenegadoError) {
          onAccesoDenegado();
          return;
        }
        setError(err instanceof Error ? err.message : "No se pudo cargar la previsualización.");
      });

    return () => {
      cancelado = true;
      if (urlCreada) URL.revokeObjectURL(urlCreada);
    };
  }, [workspaceId, clave, documento.id, documento.nombre, onAccesoDenegado]);

  const extension = extensionDe(documento.nombre);

  return (
    <div className="visor-documento">
      <div className="visor-header">
        <span>{documento.nombre}</span>
        {blobUrl !== null && (
          <a className="enlace" href={blobUrl} download={documento.nombre}>
            Descargar
          </a>
        )}
      </div>
      <div className="visor-contenido">
        {error !== null && <p className="error-mensaje">{error}</p>}
        {extension === "pdf" && blobUrl !== null && <iframe title={documento.nombre} src={blobUrl} className="preview-pdf" />}
        {texto !== null && <pre className="preview-texto">{texto}</pre>}
        <div ref={docxRef} className="preview-docx" />
      </div>
    </div>
  );
}
