import { ChatView } from "./components/Chat/ChatView";
import "./App.css";

function App() {
  return (
    <main className="app">
      <header>
        <h1>Asistente RAG de negocios</h1>
      </header>
      <ChatView />
    </main>
  );
}

export default App;
