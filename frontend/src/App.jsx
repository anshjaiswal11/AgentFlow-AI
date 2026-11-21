import { Routes, Route } from "react-router-dom"
import Navbar from "./components/Navbar"
import Dashboard from "./pages/Dashboard"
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
