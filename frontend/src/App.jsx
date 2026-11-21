import { Routes, Route } from "react-router-dom"
import Navbar from "./components/Navbar"
import Dashboard from "./pages/Dashboard"
import Chat from "./pages/Chat"
import MultiAgent from "./pages/MultiAgent"
import Agents from "./pages/Agents"
import Executions from "./pages/Executions"
import Approvals from "./pages/Approvals"
import Evaluations from "./pages/Evaluations"
import Settings from "./pages/Settings"
export default function App() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="ml-64">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/chat" element={<Chat />} />
          <Route path="/multi-agent" element={<MultiAgent />} />
          <Route path="/agents" element={<Agents />} />
          <Route path="/executions" element={<Executions />} />
          <Route path="/approvals" element={<Approvals />} />
          <Route path="/evaluations" element={<Evaluations />} />
          <Route path="/settings" element={<Settings />} />
        </Routes>
      </main>
    </div>
  )
}
