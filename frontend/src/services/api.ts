import type { ChatEvent } from "./types";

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
  const response = await fetch(`${API_BASE}/workspaces/${workspaceId}/chat`, {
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

export async function getWorkspaceConfig(workspaceId: string): Promise<{ tono: string | null; idioma: string }> {
  const response = await fetch(`${API_BASE}/workspaces/${workspaceId}/config`);
  if (!response.ok) {
    throw new Error("No se pudo cargar la configuracion del workspace.");
  }
  return response.json();
}
