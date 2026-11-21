import { useEffect, useState } from "react"
import { useLocation } from "react-router-dom"
import { get, post } from "../services/api"
import { Play, Activity, Clock, CheckCircle, XCircle, AlertCircle, ChevronDown, ChevronUp, Bot } from "lucide-react"

export default function Executions() {
  const location = useLocation()
  const queryParams = new URLSearchParams(location.search)
  const initialAgentId = queryParams.get("agent_id") || ""

  const [execs, setExecs] = useState([])
  const [agentId, setAgentId] = useState(initialAgentId)
  const [input, setInput] = useState("")
  const [agents, setAgents] = useState([])
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState("")
  const [success, setSuccess] = useState("")
  const [expandedId, setExpandedId] = useState(null)
  const [details, setDetails] = useState({})

  async function loadData() {
    try {
      const [exData, agData] = await Promise.all([
        get("/executions").catch(() => []),
        get("/agents").catch(() => []),
      ])
      setExecs(Array.isArray(exData) ? exData : exData.executions || exData.items || [])
      setAgents(Array.isArray(agData) ? agData : agData.agents || agData.items || [])
    } catch (err) {
      console.error("Load executions error:", err)
    }
  }

  useEffect(() => {
    loadData()
    if (initialAgentId) {
      setAgentId(initialAgentId)
    }

    // Auto-poll every 2 seconds for real-time state transitions
    const timer = setInterval(() => {
      get("/executions")
        .then((exData) => {
          setExecs(Array.isArray(exData) ? exData : exData.executions || exData.items || [])
        })
        .catch(() => {})

      if (expandedId) {
        get(`/executions/${expandedId}`)
          .then((data) => {
            setDetails((prev) => ({ ...prev, [expandedId]: data }))
          })
          .catch(() => {})
      }
    }, 2000)

    return () => clearInterval(timer)
  }, [initialAgentId, expandedId])

  async function toggleDetails(id) {
    if (expandedId === id) {
      setExpandedId(null)
      return
    }
    setExpandedId(id)
    if (!details[id]) {
      try {
        const data = await get(`/executions/${id}`)
        setDetails((prev) => ({ ...prev, [id]: data }))
      } catch (err) {
        console.error("Failed to fetch execution details:", err)
      }
    }
  }

  async function run(e) {
    if (e) e.preventDefault()
    if (!agentId) {
      setError("Please select an agent to execute.")
      return
    }
    if (!input.trim()) {
      setError("Please describe the task for the agent.")
      return
    }

    try {
      setIsRunning(true)
      setError("")
      setSuccess("")

      const ex = await post("/executions", {
        agent_id: agentId,
        task: input.trim(),
      })

      setExecs((prev) => [ex, ...prev])
      setSuccess(`Execution #${ex.id.slice(0, 8)} dispatched. ReAct reasoning active...`)
      setInput("")
    } catch (err) {
      console.error("Execution dispatch failed:", err)
      setError(err.message || "Failed to start execution.")
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Agent Executions</h1>
        <p className="text-gray-500 mt-1">
          Trigger tasks, observe multi-step ReAct reasoning, and monitor live status transitions.
        </p>
      </div>

      {error && (
        <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl flex items-center gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{error}</span>
        </div>
      )}
      {success && (
        <div className="mb-6 bg-emerald-50 border border-emerald-200 text-emerald-700 px-4 py-3 rounded-xl flex items-center gap-3">
          <CheckCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{success}</span>
        </div>
      )}

      {/* Run Agent Card */}
      <div className="bg-white p-6 rounded-2xl border border-gray-200 mb-8 shadow-sm">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Play className="w-5 h-5 text-indigo-600" /> Start Task Execution
        </h2>
        <form onSubmit={run} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
                Select Agent
              </label>
              <select
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                value={agentId}
                onChange={(e) => setAgentId(e.target.value)}
                required
              >
                <option value="">-- Choose Agent --</option>
                {agents.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
                Task Instruction
              </label>
              <div className="flex gap-2">
                <input
                  className="flex-1 border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="e.g. Calculate (125 * 45) + 350 using calculator tool"
                  required
                />
                <button
                  type="submit"
                  disabled={isRunning}
                  className="bg-indigo-600 text-white px-5 py-2 rounded-lg font-medium text-sm flex items-center gap-2 hover:bg-indigo-700 transition disabled:opacity-50"
                >
                  <Play className="w-4 h-4" />
                  {isRunning ? "Starting..." : "Run"}
                </button>
              </div>
            </div>
          </div>
        </form>
      </div>

      {/* Executions History */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <h2 className="text-xl font-bold text-gray-900">Execution History ({execs.length})</h2>
          <span className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-600 bg-emerald-50 px-2 py-0.5 rounded-full">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span> Live Auto-Polling
          </span>
        </div>
        <button
          onClick={loadData}
          className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold"
        >
          ↻ Refresh
        </button>
      </div>

      {execs.length === 0 ? (
        <div className="bg-white rounded-2xl border border-dashed border-gray-300 p-12 text-center">
          <Activity className="w-12 h-12 text-gray-300 mx-auto mb-3" />
          <h3 className="font-semibold text-gray-700 mb-1">No executions yet</h3>
          <p className="text-sm text-gray-400">
            Submit a task above to see the ReAct execution engine in action!
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {execs.map((e) => {
            const isCompleted = e.status === "COMPLETED"
            const isFailed = e.status === "FAILED"
            const isPending = e.status === "PENDING"
            const isRunningState = e.status === "RUNNING"
            const isWaiting = e.status === "WAITING_APPROVAL"
            const isExpanded = expandedId === e.id
            const stepList = details[e.id]?.steps || []

            return (
              <div
                key={e.id}
                className="bg-white p-5 rounded-2xl border border-gray-200 shadow-sm transition"
              >
                <div className="flex justify-between items-start mb-3">
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-gray-400 font-semibold">#{e.id.slice(0, 8)}</span>
                    <span
                      className={`text-[11px] font-bold px-2.5 py-0.5 rounded-full ${
                        isCompleted
                          ? "bg-emerald-100 text-emerald-700"
                          : isFailed
                          ? "bg-red-100 text-red-700"
                          : isWaiting
                          ? "bg-amber-100 text-amber-700"
                          : isRunningState
                          ? "bg-blue-100 text-blue-700 animate-pulse"
                          : "bg-gray-100 text-gray-700"
                      }`}
                    >
                      {e.status}
                    </span>
                  </div>
                  <button
                    onClick={() => toggleDetails(e.id)}
                    className="text-xs text-indigo-600 hover:text-indigo-800 font-semibold flex items-center gap-1"
                  >
                    {isExpanded ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
                    {isExpanded ? "Hide Steps" : "View Steps"}
                  </button>
                </div>

                <h4 className="font-semibold text-gray-900 text-base mb-2">{e.task}</h4>

                {/* Live or Final Result */}
                {e.result && (
                  <div className="mt-3 p-3.5 bg-emerald-50 rounded-xl text-xs text-emerald-900 border border-emerald-100">
                    <span className="font-bold block mb-1">Final Result:</span>
                    {e.result}
                  </div>
                )}
                {e.error && (
                  <div className="mt-3 p-3.5 bg-red-50 rounded-xl text-xs text-red-700 border border-red-100">
                    <span className="font-bold block mb-1">Execution Error:</span>
                    {e.error}
                  </div>
                )}

                {/* Steps Expansion Drawer */}
                {isExpanded && (
                  <div className="mt-4 pt-4 border-t border-gray-100">
                    <h5 className="text-xs font-bold uppercase tracking-wider text-gray-500 mb-3">
                      ReAct Reasoning Trace ({stepList.length} steps)
                    </h5>
                    {stepList.length === 0 ? (
                      <div className="text-xs text-gray-400 py-2">Loading steps or no intermediate steps recorded.</div>
                    ) : (
                      <div className="space-y-2.5">
                        {stepList.map((st) => (
                          <div
                            key={st.id}
                            className="p-3 bg-gray-50 rounded-xl border border-gray-100 text-xs font-mono"
                          >
                            <div className="flex items-center justify-between text-[11px] text-gray-400 mb-1">
                              <span className="font-bold text-indigo-600">Step {st.step_number}: {st.step_type}</span>
                              <span>{st.duration_ms}ms · {st.tokens_used} tokens</span>
                            </div>
                            <div className="text-gray-800 whitespace-pre-wrap">{st.content}</div>
                            {st.tool_name && (
                              <div className="mt-1.5 pt-1.5 border-t border-gray-200 text-[11px] text-gray-600">
                                <strong>Tool:</strong> {st.tool_name}
                                {st.tool_input && (
                                  <div><strong>Input:</strong> {JSON.stringify(st.tool_input)}</div>
                                )}
                                {st.tool_output && (
                                  <div><strong>Output:</strong> {st.tool_output}</div>
                                )}
                              </div>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                <div className="pt-3 mt-4 border-t border-gray-100 flex items-center justify-between text-xs text-gray-400">
                  <span>Tokens Consumed: {e.total_tokens ?? 0}</span>
                  <span>Reasoning Steps: {e.total_steps ?? 0}</span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
