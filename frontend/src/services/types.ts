export interface Workspace {
  id: string;
  nombre: string;
}

export interface WorkspaceCreado extends Workspace {
  /** Access key of the new business: returned only in this response. */
  clave: string;
}

export type Pestana = "chat" | "documentos";

export interface Sesion {
  workspace: Workspace;
  clave: string;
}

export type EstadoDocumento = "PENDING" | "PROCESSING" | "INDEXED" | "ERROR";

export interface DocumentOut {
  id: string;
  workspace_id: string;
  nombre: string;
  hash: string;
  paginas: number | null;
  estado: EstadoDocumento;
  fecha: string;
  detalle_error: string | null;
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
