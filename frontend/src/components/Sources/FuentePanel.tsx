import type { Fragmento } from "../../services/types";

interface FuentePanelProps {
  seleccion: { fragmento: Fragmento; numero: number } | null;
  onAbrirDocumento: (fichero: string) => void;
}

export function FuentePanel({ seleccion, onAbrirDocumento }: FuentePanelProps) {
  if (seleccion === null) {
    return (
      <div className="fuente-panel fuente-panel-vacio">
        <div className="fuente-panel-icono">📄</div>
        <p className="fuente-panel-titulo">Fuente</p>
        <p className="campo-ayuda">Cuando preguntes, aquí aparecerá el fragmento del documento que respalda la respuesta.</p>
      </div>
    );
  }

  const { fragmento, numero } = seleccion;

  return (
    <div className="fuente-panel">
      <div className="fuente-panel-header">
        <div>
          <p className="fuente-panel-nombre">{fragmento.fichero}</p>
          <p className="campo-ayuda">
            Fuente {numero}
            {fragmento.pagina !== null && `, página ${fragmento.pagina}`}
          </p>
        </div>
        <button type="button" className="enlace" onClick={() => onAbrirDocumento(fragmento.fichero)}>
          Abrir documento
        </button>
      </div>
      <div className="fuente-panel-cuerpo">
        {fragmento.apartado !== null && <p className="fragmento-origen">{fragmento.apartado}</p>}
        <blockquote>{fragmento.texto}</blockquote>
      </div>
    </div>
  );
}
