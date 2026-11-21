import { useEffect, useState } from "react"
import { get, post } from "../services/api"
export default function Approvals() {
  const [approvals, setApprovals] = useState([])
  useEffect(() => { get("/executions").then(execs => {
    // stub: list approvals via executions
    setApprovals([])
  }) }, [])
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-6">Approvals</h1>
      <div className="bg-white p-6 rounded-xl border border-gray-200">
        <p className="text-gray-600">Approval workflow: pending actions appear here for review.</p>
      </div>
    </div>
  )
}
