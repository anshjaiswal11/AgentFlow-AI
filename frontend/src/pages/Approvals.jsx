import { useEffect, useState } from "react"
import { get, post } from "../services/api"
import { ShieldCheck, Check, X, AlertCircle } from "lucide-react"

export default function Approvals() {
  const [approvals, setApprovals] = useState([])
  const [loading, setLoading] = useState(true)
  const [actionMsg, setActionMsg] = useState("")

  async function loadApprovals() {
    try {
      setLoading(true)
      const data = await get("/approvals")
      const list = Array.isArray(data) ? data : data.items || []
      setApprovals(list)
    } catch (err) {
      console.error("Load approvals error:", err)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadApprovals()
  }, [])

  async function handleDecision(id, decision) {
    try {
      await post(`/approvals/${id}/respond`, {
        decision: decision,
        comment: `Operator decision: ${decision}`,
      })
      setActionMsg(`Request ${decision === "approve" ? "Approved" : "Rejected"} successfully.`)
      loadApprovals()
    } catch (err) {
      console.error("Approval action failed:", err)
      setActionMsg(`Failed to process decision: ${err.message}`)
    }
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-gray-900">Human Governance & Approvals</h1>
        <p className="text-gray-500 mt-1">
          Review and approve sensitive agent actions (e.g. database mutations, emails) before execution.
        </p>
      </div>

      {actionMsg && (
        <div className="mb-6 bg-indigo-50 border border-indigo-200 text-indigo-700 px-4 py-3 rounded-xl flex items-center gap-3">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span className="text-sm">{actionMsg}</span>
        </div>
      )}

      {loading ? (
        <div className="text-center py-12 text-gray-400">Loading pending requests...</div>
      ) : approvals.length === 0 ? (
        <div className="bg-white rounded-2xl border border-dashed border-gray-300 p-12 text-center">
          <ShieldCheck className="w-12 h-12 text-gray-300 mx-auto mb-3" />
          <h3 className="font-semibold text-gray-700 mb-1">No pending approvals</h3>
          <p className="text-sm text-gray-400">
            When an agent attempts a sensitive action (like a database query), it will pause and appear here.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((req) => (
            <div
              key={req.id}
              className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4"
            >
              <div>
                <div className="flex items-center gap-2 mb-1">
                  <span className="text-xs uppercase font-bold px-2.5 py-0.5 rounded bg-amber-100 text-amber-800">
                    {req.action_type || "Sensitive Action"}
                  </span>
                  <span className="text-xs text-gray-400">#{req.id.slice(0, 8)}</span>
                </div>
                <h4 className="font-semibold text-gray-900 text-base">{req.action_description}</h4>
                {req.proposed_input && (
                  <pre className="mt-2 p-2.5 bg-gray-50 rounded-lg text-xs text-gray-700 font-mono overflow-x-auto max-w-xl">
                    {JSON.stringify(req.proposed_input, null, 2)}
                  </pre>
                )}
              </div>

              <div className="flex items-center gap-2 flex-shrink-0">
                <button
                  onClick={() => handleDecision(req.id, "approve")}
                  className="bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5 transition"
                >
                  <Check className="w-4 h-4" /> Approve
                </button>
                <button
                  onClick={() => handleDecision(req.id, "reject")}
                  className="bg-red-50 hover:bg-red-600 hover:text-white text-red-600 text-xs font-semibold px-4 py-2 rounded-lg flex items-center gap-1.5 transition"
                >
                  <X className="w-4 h-4" /> Reject
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
