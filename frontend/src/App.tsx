import { useState } from "react";
import { AdminView } from "./components/Admin/AdminView";
import { EntradaView } from "./components/Acceso/EntradaView";
import { ChatView } from "./components/Chat/ChatView";
import { Logo } from "./components/Logo";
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

  if (!sesion) {
    return administrando ? (
      <AdminView onVolver={() => setAdministrando(false)} />
    ) : (
      <EntradaView onEntrar={entrar} onAdministracion={() => setAdministrando(true)} aviso={aviso} />
    );
  }

  return (
    <div className="app-shell">
      <header className="app-header">
        <div className="marca">
          <Logo />
          <h1>{sesion.workspace.nombre}</h1>
        </div>
        <button type="button" className="btn-salir" onClick={() => salir()}>
          Salir
        </button>
      </header>
      <div className="app-content">
        {aviso !== null && <p className="error-mensaje aviso-sesion">{aviso}</p>}
        <ChatView
          key={sesion.workspace.id}
          sesion={sesion}
          onAccesoDenegado={() => salir("La clave de acceso ya no es válida. Vuelve a entrar.")}
        />
      </div>
    </div>
  );
}

export default App;
