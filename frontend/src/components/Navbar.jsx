import { Link } from "react-router-dom"
import { LayoutDashboard, Bot, Activity, ShieldCheck, BarChart3, Settings, MessagesSquare, Network } from "lucide-react"
export default function Navbar() {
  const links = [
    { path: "/", label: "Dashboard", icon: LayoutDashboard },
    { path: "/chat", label: "Agent Chat & Follow-up", icon: MessagesSquare },
    { path: "/multi-agent", label: "Multi-Agent Teams", icon: Network },
    { path: "/agents", label: "Agents", icon: Bot },
    { path: "/executions", label: "Executions", icon: Activity },
    { path: "/approvals", label: "Approvals", icon: ShieldCheck },
    { path: "/evaluations", label: "Evaluations", icon: BarChart3 },
    { path: "/settings", label: "Settings", icon: Settings },
  ]
  return (
    <nav className="fixed w-64 h-full bg-white border-r border-gray-200">
      <div className="p-6 border-b border-gray-200">
        <h1 className="font-bold text-xl text-indigo-600 tracking-tight">Agentic AI</h1>
      </div>
      <div className="p-4 space-y-1">
        {links.map((l) => (
          <Link key={l.path} to={l.path} className="flex items-center gap-3 px-4 py-3 rounded-lg text-gray-600 hover:bg-gray-100 hover:text-indigo-600 transition">
            <l.icon className="w-5 h-5" />
            <span className="text-sm font-medium">{l.label}</span>
          </Link>
        ))}
      </div>
    </nav>
  )
}
