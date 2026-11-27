import { useEffect, useState } from "react";
import { AccesoDenegadoError, listWorkspaces, verificarClave } from "../../services/api";
import type { Sesion, Workspace } from "../../services/types";

interface EntradaViewProps {
  onEntrar: (sesion: Sesion) => void;
  onAdministracion: () => void;
}

export function EntradaView({ onEntrar, onAdministracion }: EntradaViewProps) {
  const [workspaces, setWorkspaces] = useState<Workspace[] | null>(null);
  const [cargaError, setCargaError] = useState<string | null>(null);
  const [workspaceId, setWorkspaceId] = useState("");
  const [clave, setClave] = useState("");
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
    <div className="entrada">
      <h2>Acceso de negocio</h2>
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
          <input
            id="clave"
            type="password"
            autoComplete="off"
            value={clave}
            onChange={(e) => setClave(e.target.value)}
            disabled={comprobando}
          />
          <button type="submit" disabled={comprobando || clave.trim() === ""}>
            {comprobando ? "Comprobando..." : "Entrar"}
          </button>
          {error !== null && <p className="error-mensaje">{error}</p>}
        </form>
      )}
      <button type="button" className="enlace" onClick={onAdministracion}>
        Administración de la plataforma
      </button>
    </div>
  );
}
