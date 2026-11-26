import type { ChatEvent, DocumentOut, Workspace } from "./types";

async function readErrorDetail(response: Response, fallback: string): Promise<string> {
  try {
    const body = await response.json();
    return typeof body.detail === "string" ? body.detail : fallback;
  } catch {
    return fallback;
  }
}

const API_BASE = "http://localhost:8000";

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

export async function* streamChat(workspaceId: string, pregunta: string): AsyncGenerator<ChatEvent> {
  const response = await fetch(`${API_BASE}/workspaces/${encodeURIComponent(workspaceId)}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pregunta }),
  });

  if (response.status === 404) {
    throw new Error("Workspace no encontrado.");
  }
  if (!response.ok || response.body === null) {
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

export async function createWorkspace(id: string, nombre: string): Promise<Workspace> {
  const response = await fetch(`${API_BASE}/workspaces`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id, nombre }),
  });
  if (!response.ok) {
    throw new Error(await readErrorDetail(response, "No se pudo crear el negocio."));
  }
  return response.json();
}

export async function listDocuments(workspaceId: string): Promise<DocumentOut[]> {
  const response = await fetch(`${API_BASE}/workspaces/${encodeURIComponent(workspaceId)}/documents`);
  if (!response.ok) {
    throw new Error("No se pudo cargar la lista de documentos.");
  }
  return response.json();
}

export async function uploadDocument(workspaceId: string, file: File): Promise<DocumentOut> {
  const body = new FormData();
  body.append("file", file);
  const response = await fetch(`${API_BASE}/workspaces/${encodeURIComponent(workspaceId)}/documents`, {
    method: "POST",
    body,
  });
  if (!response.ok) {
    throw new Error(await readErrorDetail(response, "No se pudo subir el documento."));
  }
  return response.json();
}

export async function deleteDocument(workspaceId: string, documentId: string): Promise<void> {
  const response = await fetch(
    `${API_BASE}/workspaces/${encodeURIComponent(workspaceId)}/documents/${encodeURIComponent(documentId)}`,
    { method: "DELETE" },
  );
  if (!response.ok) {
    throw new Error(await readErrorDetail(response, "No se pudo borrar el documento."));
  }
}
