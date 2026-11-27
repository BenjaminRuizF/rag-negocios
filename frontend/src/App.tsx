import { useState } from "react";
import { AdminView } from "./components/Admin/AdminView";
import { EntradaView } from "./components/Acceso/EntradaView";
import { ChatView } from "./components/Chat/ChatView";
import type { Sesion } from "./services/types";
import "./App.css";

const SESION_KEY = "rag-negocios.sesion";

// The business session lives only in this browser tab (sessionStorage);
// storage may be unavailable (private mode), so every access is guarded.
function leerSesion(): Sesion | null {
  try {
    const raw = sessionStorage.getItem(SESION_KEY);
    return raw ? (JSON.parse(raw) as Sesion) : null;
  } catch {
    return null;
  }
}

function guardarSesion(sesion: Sesion | null) {
  try {
    if (sesion === null) sessionStorage.removeItem(SESION_KEY);
    else sessionStorage.setItem(SESION_KEY, JSON.stringify(sesion));
  } catch {
    // Without storage the session simply does not survive a reload.
  }
}

function App() {
  const [sesion, setSesion] = useState<Sesion | null>(leerSesion);
  const [administrando, setAdministrando] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);

  function entrar(nueva: Sesion) {
    guardarSesion(nueva);
    setSesion(nueva);
    setAviso(null);
  }

  function salir(mensaje: string | null = null) {
    guardarSesion(null);
    setSesion(null);
    setAviso(mensaje);
  }

  return (
    <main className="app">
      <header className="app-header">
        <h1>{sesion ? sesion.workspace.nombre : "Asistente RAG de negocios"}</h1>
        {sesion && (
          <button type="button" className="enlace" onClick={() => salir()}>
            Salir
          </button>
        )}
      </header>
      {aviso !== null && <p className="error-mensaje aviso-sesion">{aviso}</p>}
      {sesion ? (
        <ChatView
          key={sesion.workspace.id}
          sesion={sesion}
          onAccesoDenegado={() => salir("La clave de acceso ya no es válida. Vuelve a entrar.")}
        />
      ) : administrando ? (
        <AdminView onVolver={() => setAdministrando(false)} />
      ) : (
        <EntradaView onEntrar={entrar} onAdministracion={() => setAdministrando(true)} />
      )}
    </main>
  );
}

export default App;
