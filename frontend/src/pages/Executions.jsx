import { useEffect, useState } from "react"
import { get, post } from "../services/api"
export default function Executions() {
  const [execs, setExecs] = useState([])
  const [agentId, setAgentId] = useState("")
  const [input, setInput] = useState("")
  const [agents, setAgents] = useState([])
  useEffect(() => {
    get("/executions").then(setExecs)
    get("/agents").then(setAgents)
  }, [])
  async function run() {
    const ex = await post("/executions", { agent_id: Number(agentId), input_text: input })
    setExecs([ex, ...execs])
    setInput("")
  }
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-6">Executions</h1>
      <div className="bg-white p-6 rounded-xl border border-gray-200 mb-6">
        <h2 className="font-semibold mb-4">Run Agent</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <select className="border rounded-lg px-4 py-2" value={agentId} onChange={e=>setAgentId(e.target.value)}>
            <option value="">Select agent</option>
            {agents.map(a => <option key={a.id} value={a.id}>{a.name}</option>)}
          </select>
          <input className="border rounded-lg px-4 py-2" value={input} onChange={e=>setInput(e.target.value)} placeholder="Input text"/>
          <button className="bg-indigo-600 text-white px-4 py-2 rounded-lg hover:bg-indigo-700" onClick={run}>Run</button>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {execs.map(e => (
          <div key={e.id} className="bg-white p-5 rounded-xl border border-gray-200">
            <div className="flex justify-between items-start mb-2">
              <span className="text-xs font-bold text-gray-500">#{e.id}</span>
              <span className={`text-xs px-2 py-1 rounded-full ${e.status==="completed"?"bg-emerald-100 text-emerald-700":e.status==="failed"?"bg-red-100 text-red-700":"bg-gray-100 text-gray-700"}`}>{e.status}</span>
            </div>
            <p className="text-sm text-gray-600 mb-2">{e.input_text}</p>
            {e.output_text && <p className="text-sm mt-2">{e.output_text}</p>}
          </div>
        ))}
      </div>
    </div>
  )
}
