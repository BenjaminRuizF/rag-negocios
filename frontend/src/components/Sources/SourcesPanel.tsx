import type { Afirmacion, Fragmento } from "../../services/types";

interface Props {
  afirmaciones: Afirmacion[];
  fragmentos: Fragmento[];
  onSeleccionarFuente: (fragmento: Fragmento, numero: number) => void;
}

export function SourcesPanel({ afirmaciones, fragmentos, onSeleccionarFuente }: Props) {
  if (afirmaciones.length === 0) {
    return null;
  }

  const fragmentoPorId = new Map(fragmentos.map((fragmento) => [fragmento.id, fragmento]));

  // Sequential numbering (1, 2, 3...), shared across all claims in this
  // answer, in order of first appearance — not the internal chunk id.
  const numeroPorFuente = new Map<string, number>();
  for (const afirmacion of afirmaciones) {
    for (const fuenteId of afirmacion.fuentes) {
      if (!numeroPorFuente.has(fuenteId)) {
        numeroPorFuente.set(fuenteId, numeroPorFuente.size + 1);
      }
    }
  }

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
              afirmacion.fuentes.map((fuenteId) => {
                const fragmento = fragmentoPorId.get(fuenteId);
                const numero = numeroPorFuente.get(fuenteId);
                if (fragmento === undefined || numero === undefined) return null;
                return (
                  <button
                    key={fuenteId}
                    type="button"
                    className="fuente-badge"
                    onClick={() => onSeleccionarFuente(fragmento, numero)}
                  >
                    {numero}
                  </button>
                );
              })
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
