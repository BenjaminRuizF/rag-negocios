import { useState } from "react";
import type { Afirmacion, Fragmento } from "../../services/types";

interface Props {
  afirmaciones: Afirmacion[];
  fragmentos: Fragmento[];
}

export function SourcesPanel({ afirmaciones, fragmentos }: Props) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  if (afirmaciones.length === 0) {
    return null;
  }

  const fragmentoPorId = new Map(fragmentos.map((fragmento) => [fragmento.id, fragmento]));

  return (
    <div className="sources-panel">
      <h4>Fuentes</h4>
      <ul>
        {afirmaciones.map((afirmacion, index) => (
          <li key={index}>
            <span className="afirmacion-texto">{afirmacion.texto}</span>{" "}
            {afirmacion.fuentes.length === 0 ? (
              <em className="sin-fuente">sin fuente verificada</em>
            ) : (
              afirmacion.fuentes.map((fuenteId) => (
                <button
                  key={fuenteId}
                  type="button"
                  className="fuente-badge"
                  onClick={() => setExpandedId(expandedId === fuenteId ? null : fuenteId)}
                >
                  {fuenteId}
                </button>
              ))
            )}
            {afirmacion.fuentes.map((fuenteId) => {
              const fragmento = fragmentoPorId.get(fuenteId);
              if (fragmento === undefined || expandedId !== fuenteId) {
                return null;
              }
              return (
                <div key={fuenteId} className="fragmento-detalle">
                  <div className="fragmento-origen">
                    {fragmento.fichero}
                    {fragmento.pagina !== null && ` · página ${fragmento.pagina}`}
                    {fragmento.apartado !== null && ` · ${fragmento.apartado}`}
                  </div>
                  <blockquote>{fragmento.texto}</blockquote>
                </div>
              );
            })}
          </li>
        ))}
      </ul>
    </div>
  );
}
