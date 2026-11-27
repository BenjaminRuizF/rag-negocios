import type { ChatEvent, DocumentOut, Workspace, WorkspaceCreado } from "./types";

const API_BASE = "http://localhost:8000";

/** The key was rejected (401): the session must end. */
export class AccesoDenegadoError extends Error {
  constructor() {
    super("La clave de acceso no es válida o ha cambiado. Vuelve a entrar.");
    this.name = "AccesoDenegadoError";
  }
}

function authHeaders(clave: string): Record<string, string> {
  return { Authorization: `Bearer ${clave}` };
}

function workspaceUrl(workspaceId: string, path: string): string {
  return `${API_BASE}/workspaces/${encodeURIComponent(workspaceId)}${path}`;
}

async function readErrorDetail(response: Response, fallback: string): Promise<string> {
  try {
    const body = await response.json();
    return typeof body.detail === "string" ? body.detail : fallback;
  } catch {
    return fallback;
  }
}

async function ensureOk(response: Response, fallback: string): Promise<void> {
  if (response.status === 401) {
    throw new AccesoDenegadoError();
  }
  if (!response.ok) {
    throw new Error(await readErrorDetail(response, fallback));
  }
}

function parseBlock(block: string): ChatEvent | null {
  let eventType: string | null = null;
  const dataLines: string[] = [];

  for (const line of block.split("\n")) {
    if (line.startsWith("event:")) {
      eventType = line.slice("event:".length).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice("data:".length).trim());
    }
  }

  if (eventType === null || dataLines.length === 0) {
    return null;
  }

  return { event: eventType, data: JSON.parse(dataLines.join("\n")) } as ChatEvent;
}

export async function* streamChat(workspaceId: string, clave: string, pregunta: string): AsyncGenerator<ChatEvent> {
  const response = await fetch(workspaceUrl(workspaceId, "/chat"), {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(clave) },
    body: JSON.stringify({ pregunta }),
  });

  await ensureOk(response, "No se pudo conectar con el asistente.");
  if (response.body === null) {
    throw new Error("No se pudo conectar con el asistente.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");

    let sepIndex: number;
    while ((sepIndex = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, sepIndex);
      buffer = buffer.slice(sepIndex + 2);
      const parsed = parseBlock(block);
      if (parsed !== null) {
        yield parsed;
      }
    }
  }
}

export async function listWorkspaces(): Promise<Workspace[]> {
  const response = await fetch(`${API_BASE}/workspaces`);
  if (!response.ok) {
    throw new Error("No se pudo cargar la lista de negocios.");
  }
  return response.json();
}

/** Checks a business key against the backend (any protected endpoint would do). */
export async function verificarClave(workspaceId: string, clave: string): Promise<void> {
  const response = await fetch(workspaceUrl(workspaceId, "/config"), { headers: authHeaders(clave) });
  await ensureOk(response, "No se pudo comprobar la clave.");
}

export async function createWorkspace(id: string, nombre: string, claveAdmin: string): Promise<WorkspaceCreado> {
  const response = await fetch(`${API_BASE}/workspaces`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders(claveAdmin) },
    body: JSON.stringify({ id, nombre }),
  });
  if (response.status === 401) {
    throw new Error("La clave de administración no es válida.");
  }
  await ensureOk(response, "No se pudo crear el negocio.");
  return response.json();
}

export async function listDocuments(workspaceId: string, clave: string): Promise<DocumentOut[]> {
  const response = await fetch(workspaceUrl(workspaceId, "/documents"), { headers: authHeaders(clave) });
  await ensureOk(response, "No se pudo cargar la lista de documentos.");
  return response.json();
}

export async function uploadDocument(workspaceId: string, clave: string, file: File): Promise<DocumentOut> {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(workspaceUrl(workspaceId, "/documents"), {
    method: "POST",
    headers: authHeaders(clave),
    body,
  });
  await ensureOk(response, "No se pudo subir el documento.");
  return response.json();
}

export async function deleteDocument(workspaceId: string, clave: string, documentId: string): Promise<void> {
  const response = await fetch(workspaceUrl(workspaceId, `/documents/${encodeURIComponent(documentId)}`), {
    method: "DELETE",
    headers: authHeaders(clave),
  });
  await ensureOk(response, "No se pudo borrar el documento.");
}
