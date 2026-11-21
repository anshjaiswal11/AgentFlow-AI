import { useEffect, useState } from "react"
import { useLocation } from "react-router-dom"
import { MeterSquare, Users, Activity as ActivityIcon, Bot } from "lucide-react"
import { get } from "../services/api"
export default function Dashboard() {
  const [usage, setUsage] = useState(null)
  useEffect(() => { get("/usage").then(setUsage) }, [])
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-6">Dashboard</h1>
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        {[ {label: "Agents", value: usage?.total_agents ?? 0, icon: Bot, color: "bg-indigo-100 text-indigo-600"},
          {label: "Executions", value: usage?.total_executions ?? 0, icon: ActivityIcon, color: "bg-blue-100 text-blue-600"},
          {label: "Approvals", value: 0, icon: Users, color: "bg-amber-100 text-amber-600"},
          {label: "Evals", value: usage?.total_evaluations ?? 0, icon: MeterSquare, color: "bg-emerald-100 text-emerald-600"} ].map((c, i) => (
          <div key={i} className="bg-white p-6 rounded-xl border border-gray-200">
            <c.icon className={`w-8 h-8 mb-3 ${c.color}`} />
            <div className="text-2xl font-bold">{c.value}</div>
            <div className="text-sm text-gray-500">{c.label}</div>
          </div>
        ))}
      </div>
    </div>
  )
}
