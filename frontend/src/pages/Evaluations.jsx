import { useEffect, useState } from "react"
import { get, post } from "../services/api"
import { Award, Play, CheckCircle2, XCircle, AlertCircle } from "lucide-react"

export default function Evaluations() {
  const [agents, setAgents] = useState([])
  const [agentId, setAgentId] = useState("")
  const [dataset, setDataset] = useState([])
  const [results, setResults] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")

  useEffect(() => {
    get("/agents")
      .then((data) => {
        const list = Array.isArray(data) ? data : (data.agents || data.items || [])
        setAgents(list)
        if (list.length > 0) setAgentId(list[0].id)
      })
      .catch((err) => console.error("Failed to load agents:", err))

    get("/analytics/evaluation/dataset")
      .then((data) => {
        setDataset(data.test_cases || [])
      })
      .catch((err) => console.error("Failed to load eval dataset:", err))
  }, [])

  async function handleRun(e) {
    if (e) e.preventDefault()
    if (!agentId) {
      setError("Please select an agent to evaluate.")
      return
    }

    try {
      setLoading(true)
      setError("")
      const res = await post("/analytics/evaluation/run", {
        agent_id: agentId,
      })
      setResults(res)
    } catch (err) {
      console.error("Evaluation run failed:", err)
      setError(err.message || "Evaluation failed.")
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Agent Evaluations</h1>
        <p className="text-gray-500 mt-1">
          Standardized benchmark evaluation testing tool selection and task reasoning.
        </p>
      </div>

      {error && (
        <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl flex items-center gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{error}</span>
        </div>
      )}

      {/* Benchmark Runner Card */}
      <div className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm mb-8">
        <h2 className="text-lg font-semibold text-gray-900 mb-4 flex items-center gap-2">
          <Award className="w-5 h-5 text-indigo-600" /> Run Benchmark Evaluation
        </h2>
        <form onSubmit={handleRun} className="flex flex-col sm:flex-row items-center gap-4">
          <div className="w-full sm:flex-1">
            <select
              className="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              value={agentId}
              onChange={(e) => setAgentId(e.target.value)}
              required
            >
              <option value="">-- Choose Agent to Evaluate --</option>
              {agents.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            disabled={loading || !agentId}
            className="w-full sm:w-auto bg-indigo-600 hover:bg-indigo-700 text-white font-medium text-sm px-6 py-2.5 rounded-lg flex items-center justify-center gap-2 transition disabled:opacity-50"
          >
            <Play className="w-4 h-4" />
            {loading ? "Running Benchmark..." : "Run Benchmark"}
          </button>
        </form>
      </div>

      {/* Results View */}
      {results && (
        <div className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm mb-8">
          <div className="flex items-center justify-between mb-6 pb-4 border-b border-gray-100">
            <div>
              <h3 className="text-xl font-bold text-gray-900">
                Evaluation Results for {results.agent_name}
              </h3>
              <p className="text-xs text-gray-500 mt-0.5">
                {results.passed_tests} of {results.total_tests} test cases passed
              </p>
            </div>
            <div className="text-right">
              <span className="text-3xl font-extrabold text-indigo-600">
                {results.score_percent}%
              </span>
              <span className="text-xs text-gray-400 block uppercase font-medium">Score</span>
            </div>
          </div>

          <div className="space-y-3">
            {(results.results || []).map((r, i) => (
              <div
                key={i}
                className="p-4 bg-gray-50 rounded-xl border border-gray-100 flex items-center justify-between gap-4"
              >
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-mono text-gray-400">#{r.case_id}</span>
                    <span className="text-xs font-semibold text-gray-700">{r.task}</span>
                  </div>
                  <span className="text-xs text-gray-500">
                    Expected Tool: <code className="bg-white px-1.5 py-0.5 rounded border text-[11px] font-mono">{r.expected_tool || "none"}</code>
                  </span>
                </div>
                <div className="flex items-center gap-1.5 flex-shrink-0">
                  {r.status === "PASS" ? (
                    <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-emerald-100 text-emerald-700 flex items-center gap-1">
                      <CheckCircle2 className="w-3.5 h-3.5" /> PASS
                    </span>
                  ) : (
                    <span className="text-xs font-semibold px-2.5 py-1 rounded-full bg-red-100 text-red-700 flex items-center gap-1">
                      <XCircle className="w-3.5 h-3.5" /> FAIL
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Benchmark Dataset Details */}
      <div className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm">
        <h3 className="font-semibold text-gray-900 text-base mb-3">
          Standardized Benchmark Test Suite ({dataset.length} Cases)
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {dataset.map((tc) => (
            <div key={tc.id} className="p-3 bg-gray-50 rounded-xl border border-gray-100 text-xs">
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-gray-400 font-semibold">{tc.id}</span>
                <span className="font-mono bg-white px-1.5 py-0.5 rounded border text-gray-600">
                  {tc.expected_tool || "reasoning"}
                </span>
              </div>
              <p className="text-gray-700 font-medium">{tc.task}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
