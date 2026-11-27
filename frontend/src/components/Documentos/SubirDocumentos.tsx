import { useState } from "react";
import { AccesoDenegadoError, DocumentoDuplicadoError, uploadDocumentConProgreso } from "../../services/api";
import type { DocumentOut } from "../../services/types";

interface SubirDocumentosProps {
  workspaceId: string;
  clave: string;
  onAccesoDenegado: () => void;
  onDocumentoSubido: (documento: DocumentOut) => void;
  onVolver: () => void;
}

const EXTENSIONES_ADMITIDAS = [".pdf", ".docx", ".txt", ".md"];

type EstadoSubida = "subiendo" | "indexando" | "indexado" | "duplicado" | "nombre_en_uso" | "error" | "rechazado";

interface ItemSubida {
  id: string;
  nombre: string;
  estado: EstadoSubida;
  progreso: number;
  mensaje: string | null;
}

function formatoAdmitido(nombre: string): boolean {
  const lower = nombre.toLowerCase();
  return EXTENSIONES_ADMITIDAS.some((ext) => lower.endsWith(ext));
}

export function SubirDocumentos({ workspaceId, clave, onAccesoDenegado, onDocumentoSubido, onVolver }: SubirDocumentosProps) {
  const [items, setItems] = useState<ItemSubida[]>([]);
  const [arrastrando, setArrastrando] = useState(false);

  function actualizarItem(id: string, cambios: Partial<ItemSubida>) {
    setItems((prev) => prev.map((item) => (item.id === id ? { ...item, ...cambios } : item)));
  }

  function subirFichero(file: File) {
    const id = `${file.name}-${Date.now()}-${Math.random()}`;

    if (!formatoAdmitido(file.name)) {
      setItems((prev) => [
        ...prev,
        { id, nombre: file.name, estado: "rechazado", progreso: 0, mensaje: "No se ha subido: formato no admitido. Usa PDF, DOCX, MD o TXT." },
      ]);
      return;
    }

    setItems((prev) => [...prev, { id, nombre: file.name, estado: "subiendo", progreso: 0, mensaje: null }]);

    uploadDocumentConProgreso(workspaceId, clave, file, (porcentaje) => {
      actualizarItem(id, { progreso: porcentaje, estado: porcentaje >= 100 ? "indexando" : "subiendo" });
    })
      .then((documento) => {
        actualizarItem(id, { estado: "indexado", progreso: 100 });
        onDocumentoSubido(documento);
      })
      .catch((err: unknown) => {
        if (err instanceof AccesoDenegadoError) {
          onAccesoDenegado();
          return;
        }
        if (err instanceof DocumentoDuplicadoError) {
          const enUso = err.codigo === "nombre_en_uso";
          actualizarItem(id, {
            estado: enUso ? "nombre_en_uso" : "duplicado",
            progreso: 100,
            mensaje: enUso ? err.message : `${err.message} No se ha vuelto a subir.`,
          });
          return;
        }
        actualizarItem(id, { estado: "error", mensaje: err instanceof Error ? err.message : "No se pudo subir el documento." });
      });
  }

  function manejarFicheros(files: FileList | null) {
    if (!files) return;
    Array.from(files).forEach(subirFichero);
  }

  function quitar(id: string) {
    setItems((prev) => prev.filter((item) => item.id !== id));
  }

  return (
    <div className="subir-documentos">
      <div className="documentos-header">
        <h2>Añadir documentos</h2>
        <button type="button" className="enlace" onClick={onVolver}>
          Volver a la lista
        </button>
      </div>

      <label
        className={`zona-arrastre ${arrastrando ? "arrastrando" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setArrastrando(true);
        }}
        onDragLeave={() => setArrastrando(false)}
        onDrop={(e) => {
          e.preventDefault();
          setArrastrando(false);
          manejarFicheros(e.dataTransfer.files);
        }}
      >
        <div className="zona-arrastre-icono">⬆</div>
        <p className="zona-arrastre-titulo">Arrastra aquí tus archivos</p>
        <p className="campo-ayuda">PDF, DOCX, MD o TXT</p>
        <p className="campo-ayuda">O elígelos de tu equipo</p>
        <input type="file" multiple accept=".pdf,.docx,.txt,.md" onChange={(e) => manejarFicheros(e.target.files)} />
      </label>

      {items.length > 0 && (
        <ul className="lista-subidas">
          {items.map((item) => (
            <li key={item.id} className={`subida-${item.estado}`}>
              <div className="subida-cabecera">
                <span>{item.nombre}</span>
                {item.estado === "subiendo" && <span>Subiendo, {item.progreso}%</span>}
                {item.estado === "indexando" && <span>Indexando...</span>}
                {item.estado === "indexado" && <span>✓ Indexado</span>}
                {item.estado === "duplicado" && <span className="subida-etiqueta-duplicado">Ya indexado</span>}
                {item.estado === "nombre_en_uso" && <span className="subida-etiqueta-duplicado">Nombre en uso</span>}
                {(item.estado === "rechazado" || item.estado === "duplicado" || item.estado === "nombre_en_uso") && (
                  <button type="button" onClick={() => quitar(item.id)}>
                    Quitar
                  </button>
                )}
              </div>
              {item.estado === "subiendo" && (
                <div className="barra-progreso">
                  <div className="barra-progreso-relleno" style={{ width: `${item.progreso}%` }} />
                </div>
              )}
              {item.estado === "indexando" && <p className="campo-ayuda">El chat podrá usarlo cuando termine.</p>}
              {item.mensaje !== null && <p className="error-mensaje">{item.mensaje}</p>}
              {item.estado === "indexado" && (
                <button type="button" className="enlace" onClick={onVolver}>
                  Ver en la lista
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
