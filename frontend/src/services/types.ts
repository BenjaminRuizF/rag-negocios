export interface Workspace {
  id: string;
  nombre: string;
}

export interface Afirmacion {
  texto: string;
  fuentes: string[];
}

export interface Fragmento {
  id: string;
  fichero: string;
  pagina: number | null;
  apartado: string | null;
  texto: string;
}

export interface SourcesPayload {
  afirmaciones: Afirmacion[];
  fragmentos: Fragmento[];
}

export interface MetricsPayload {
  provider: string | null;
  model: string | null;
  latency_ms: number | null;
}

export interface ResultPayload {
  status: "sin_informacion";
  message: string;
}

export interface ErrorPayload {
  code: string;
  message: string;
}

export type ChatEvent =
  | { event: "token"; data: { text: string } }
  | { event: "sources"; data: SourcesPayload }
  | { event: "metrics"; data: MetricsPayload }
  | { event: "result"; data: ResultPayload }
  | { event: "error"; data: ErrorPayload }
  | { event: "done"; data: { status: string } };
