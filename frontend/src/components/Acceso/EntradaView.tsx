import { useEffect, useState } from "react";
import { AccesoDenegadoError, listWorkspaces, verificarClave } from "../../services/api";
import type { Sesion, Workspace } from "../../services/types";
import { Logo } from "../Logo";

interface EntradaViewProps {
  onEntrar: (sesion: Sesion) => void;
  onAdministracion: () => void;
  aviso: string | null;
}

export function EntradaView({ onEntrar, onAdministracion, aviso }: EntradaViewProps) {
  const [workspaces, setWorkspaces] = useState<Workspace[] | null>(null);
  const [cargaError, setCargaError] = useState<string | null>(null);
  const [workspaceId, setWorkspaceId] = useState("");
  const [clave, setClave] = useState("");
  const [mostrarClave, setMostrarClave] = useState(false);
  const [comprobando, setComprobando] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listWorkspaces()
      .then((lista) => {
        setWorkspaces(lista);
        if (lista.length > 0) setWorkspaceId(lista[0].id);
      })
      .catch((err: unknown) => {
        setCargaError(err instanceof Error ? err.message : "No se pudo cargar la lista de negocios.");
      });
  }, []);

  async function entrar(event: React.FormEvent) {
    event.preventDefault();
    const workspace = workspaces?.find((w) => w.id === workspaceId);
    if (!workspace || clave.trim() === "" || comprobando) return;

    setComprobando(true);
    setError(null);
    try {
      await verificarClave(workspace.id, clave.trim());
      onEntrar({ workspace, clave: clave.trim() });
    } catch (err) {
      setError(err instanceof AccesoDenegadoError ? "Clave incorrecta para este negocio." : "No se pudo comprobar la clave.");
    } finally {
      setComprobando(false);
    }
  }

  return (
    <div className="acceso-layout">
      <div className="acceso-panel-marca">
        <div className="marca marca-clara">
          <Logo />
          <span>Asistente RAG de negocios</span>
        </div>
        <h2 className="acceso-titular">Cada respuesta sale de tus propios documentos</h2>
        <div className="acceso-decoracion">
          <div className="decoracion-burbuja">¿Cuándo abre secretaría los viernes?</div>
          <div className="decoracion-fuente">
            <div className="decoracion-fuente-origen">
              <span>reglamento.pdf</span>
              <span>página 1</span>
            </div>
            <div className="decoracion-fuente-titulo">Horario de secretaría</div>
            <p>
              Lunes a jueves de 09:00 a 13:30 y de 16:00 a 20:00. <mark>Viernes de 09:00 a 14:00.</mark> Sábados,
              domingos y festivos, cerrado.
            </p>
          </div>
        </div>
      </div>

      <div className="acceso-panel-form">
        <h2>Acceso de negocio</h2>
        {aviso !== null && <p className="error-mensaje aviso-sesion">{aviso}</p>}
        {cargaError !== null ? (
          <p className="error-mensaje">{cargaError}</p>
        ) : workspaces === null ? (
          <p className="cargando">Cargando negocios...</p>
        ) : workspaces.length === 0 ? (
          <p className="error-mensaje">No hay negocios configurados.</p>
        ) : (
          <form onSubmit={entrar} className="entrada-form">
            <label htmlFor="workspace">Negocio</label>
            <select id="workspace" value={workspaceId} onChange={(e) => setWorkspaceId(e.target.value)}>
              {workspaces.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.nombre}
                </option>
              ))}
            </select>
            <label htmlFor="clave">Clave de acceso</label>
            <div className="campo-clave">
              <input
                id="clave"
                type={mostrarClave ? "text" : "password"}
                autoComplete="off"
                placeholder="Pega tu token bearer"
                value={clave}
                onChange={(e) => setClave(e.target.value)}
                disabled={comprobando}
              />
              <button type="button" className="enlace" onClick={() => setMostrarClave((v) => !v)}>
                {mostrarClave ? "Ocultar" : "Mostrar"}
              </button>
            </div>
            <p className="campo-ayuda">La clave que recibió tu negocio al darse de alta.</p>
            <button type="submit" disabled={comprobando || clave.trim() === ""}>
              {comprobando ? "Comprobando..." : "Entrar"}
            </button>
            {error !== null && <p className="error-mensaje">{error}</p>}
          </form>
        )}
        <hr className="separador" />
        <button type="button" className="enlace" onClick={onAdministracion}>
          Administración de la plataforma
        </button>
      </div>
    </div>
  );
}
