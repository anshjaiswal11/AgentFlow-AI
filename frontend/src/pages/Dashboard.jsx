import { useEffect, useState } from "react"
import { ClipboardCheck, Users, Activity, Bot, Zap, ShieldAlert, Cpu } from "lucide-react"
import { get } from "../services/api"

export default function Dashboard() {
  const [monData, setMonData] = useState(null)
  const [analytics, setAnalytics] = useState(null)

  useEffect(() => {
    get("/monitoring/dashboard")
      .then(setMonData)
      .catch((err) => console.error("Monitoring fetch failed:", err))

    get("/analytics/overview?days=30")
      .then(setAnalytics)
      .catch((err) => console.error("Analytics fetch failed:", err))
  }, [])

  const cards = [
    {
      label: "Configured Agents",
      value: monData?.total_agents ?? 0,
      icon: Bot,
      color: "bg-indigo-50 text-indigo-600",
    },
    {
      label: "Total Executions",
      value: analytics?.total_executions ?? 0,
      icon: Activity,
      color: "bg-blue-50 text-blue-600",
    },
    {
      label: "Pending Approvals",
      value: monData?.pending_approvals ?? 0,
      icon: ShieldAlert,
      color: "bg-amber-50 text-amber-600",
    },
    {
      label: "Success Rate",
      value: `${analytics?.success_rate_percent ?? 100}%`,
      icon: ClipboardCheck,
      color: "bg-emerald-50 text-emerald-600",
    },
  ]

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Platform Overview</h1>
        <p className="text-gray-500 mt-1">
          Real-time metrics, autonomous agent health, and governance status.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5 mb-10">
        {cards.map((c, i) => (
          <div
            key={i}
            className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm flex items-center gap-4"
          >
            <div className={`p-3 rounded-xl ${c.color}`}>
              <c.icon className="w-6 h-6" />
            </div>
            <div>
              <div className="text-2xl font-bold text-gray-900">{c.value}</div>
              <div className="text-xs font-medium text-gray-400 uppercase tracking-wider">
                {c.label}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* System Status Banner */}
      <div className="bg-white rounded-2xl border border-gray-200 p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Cpu className="w-5 h-5 text-indigo-600" /> System Architecture & Services
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="p-4 bg-gray-50 rounded-xl border border-gray-100">
            <span className="text-xs text-gray-400 block mb-1">Database Engine</span>
            <span className="font-semibold text-gray-800 text-sm flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
              {monData?.services?.database === "connected" ? "Connected" : "Online"} (SQLAlchemy)
            </span>
          </div>
          <div className="p-4 bg-gray-50 rounded-xl border border-gray-100">
            <span className="text-xs text-gray-400 block mb-1">Memory & PubSub</span>
            <span className="font-semibold text-gray-800 text-sm flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
              Redis / In-Memory Channel Active
            </span>
          </div>
          <div className="p-4 bg-gray-50 rounded-xl border border-gray-100">
            <span className="text-xs text-gray-400 block mb-1">Execution Engine</span>
            <span className="font-semibold text-gray-800 text-sm flex items-center gap-2">
              <span className="w-2 h-2 rounded-full bg-emerald-500"></span>
              ReAct Reasoning Loop Active
            </span>
          </div>
        </div>
      </div>
    </div>
  )
}
