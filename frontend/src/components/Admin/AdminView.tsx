import { useEffect, useState } from "react";
import { createWorkspace } from "../../services/api";
import type { WorkspaceCreado } from "../../services/types";
import { Logo } from "../Logo";

interface AdminViewProps {
  onVolver: () => void;
}

/** Fictitious businesses shown in rotation in the preview while the form
 * is still empty. Purely decorative: none of them exists. */
const EJEMPLOS = [
  { nombre: "Clínica Norte", id: "clinica-norte" },
  { nombre: "Panadería La Espiga", id: "panaderia-la-espiga" },
  { nombre: "Taller Mecánico Ruiz", id: "taller-ruiz" },
  { nombre: "Estudio de Yoga Lumen", id: "yoga-lumen" },
  { nombre: "Gestoría Alba", id: "gestoria-alba" },
];

const SEGUNDOS_POR_EJEMPLO = 2.6;

/** Platform administration: create a business and show its key once. The
 * administration key is kept only in this component's state, never stored. */
export function AdminView({ onVolver }: AdminViewProps) {
  const [claveAdmin, setClaveAdmin] = useState("");
  const [nuevoId, setNuevoId] = useState("");
  const [nuevoNombre, setNuevoNombre] = useState("");
  const [creando, setCreando] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [creado, setCreado] = useState<WorkspaceCreado | null>(null);

  const [indiceEjemplo, setIndiceEjemplo] = useState(0);

  const completo = claveAdmin.trim() !== "" && nuevoId.trim() !== "" && nuevoNombre.trim() !== "";
  const formularioVacio = nuevoId.trim() === "" && nuevoNombre.trim() === "";

  // The examples only rotate while nothing has been typed; as soon as the
  // admin types, the preview shows their own values.
  useEffect(() => {
    if (!formularioVacio) return;
    const intervalo = setInterval(
      () => setIndiceEjemplo((i) => (i + 1) % EJEMPLOS.length),
      SEGUNDOS_POR_EJEMPLO * 1000,
    );
    return () => clearInterval(intervalo);
  }, [formularioVacio]);

  const ejemplo = EJEMPLOS[indiceEjemplo];
  const nombreVista = formularioVacio ? ejemplo.nombre : nuevoNombre.trim() || "Nombre a mostrar";
  const idVista = formularioVacio ? ejemplo.id : nuevoId.trim();

  async function crear(event: React.FormEvent) {
    event.preventDefault();
    if (!completo || creando) return;

    setCreando(true);
    setError(null);
    try {
      const workspace = await createWorkspace(nuevoId.trim(), nuevoNombre.trim(), claveAdmin.trim());
      setCreado(workspace);
      setNuevoId("");
      setNuevoNombre("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "No se pudo crear el negocio.");
    } finally {
      setCreando(false);
    }
  }

  return (
    <div className="acceso-layout">
      <div className="acceso-panel-marca">
        <div className="marca marca-clara">
          <Logo />
          <span>Asistente RAG de negocios</span>
        </div>
        <h2 className="acceso-titular">Un espacio propio para cada negocio</h2>

        <div className="vista-previa-negocio">
          <p className="campo-ayuda-clara">Así aparecerá en la pantalla de acceso</p>
          <div className="vista-previa-select" aria-live="off">
            {/* The key restarts the entry animation on every change. */}
            <span key={nombreVista} className={formularioVacio ? "vista-previa-nombre animado" : "vista-previa-nombre"}>
              {nombreVista}
            </span>
          </div>
          {idVista !== "" && (
            <p className="campo-ayuda-clara">
              Identificador:{" "}
              <mark key={idVista} className={formularioVacio ? "animado" : undefined}>
                {idVista}
              </mark>
            </p>
          )}
        </div>
      </div>

      <div className="acceso-panel-form">
        <h2>Crear negocio</h2>
        <p className="subtitulo">Administración de la plataforma</p>
        <form onSubmit={crear} className="entrada-form">
          <label htmlFor="clave-admin">Clave de administración</label>
          <input
            id="clave-admin"
            type="password"
            autoComplete="off"
            value={claveAdmin}
            onChange={(e) => setClaveAdmin(e.target.value)}
            disabled={creando}
          />
          <label htmlFor="nuevo-id">Id del negocio</label>
          <input
            id="nuevo-id"
            type="text"
            value={nuevoId}
            onChange={(e) => setNuevoId(e.target.value)}
            placeholder="clinica-norte"
            disabled={creando}
          />
          <p className="campo-ayuda">Minúsculas, números y guiones.</p>
          <label htmlFor="nuevo-nombre">Nombre a mostrar</label>
          <input
            id="nuevo-nombre"
            type="text"
            value={nuevoNombre}
            onChange={(e) => setNuevoNombre(e.target.value)}
            placeholder="Clínica Norte"
            disabled={creando}
          />
          <button type="submit" disabled={creando || !completo}>
            {creando ? "Creando..." : "Crear negocio"}
          </button>
          {error !== null && <p className="error-mensaje">{error}</p>}
        </form>

        {creado !== null && (
          <div className="clave-creada">
            <p>
              Negocio <strong>{creado.nombre}</strong> creado. Su clave de acceso es:
            </p>
            <code>{creado.clave}</code>
            <p className="aviso">Cópiala ahora: no se volverá a mostrar. Con ella se entra en el negocio y se suben sus documentos.</p>
          </div>
        )}

        <hr className="separador" />
        <button type="button" className="enlace" onClick={onVolver}>
          Volver al acceso
        </button>
      </div>
    </div>
  );
}
