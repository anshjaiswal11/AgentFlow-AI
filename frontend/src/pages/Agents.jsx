import { useEffect, useState } from "react"
import { get, post } from "../services/api"
import AgentCard from "../components/AgentCard"
import { Plus } from "lucide-react"
export default function Agents() {
  const [agents, setAgents] = useState([])
  const [name, setName] = useState("")
  const [desc, setDesc] = useState("")
  useEffect(() => { get("/agents").then(setAgents) }, [])
  async function create() {
    const a = await post("/agents", { name, description: desc, system_prompt: "You are a helpful assistant.", model: "openrouter/auto" })
    setAgents([...agents, a])
    setName(""); setDesc("")
  }
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-6">Agents</h1>
      <div className="flex gap-3 mb-6">
        <input className="border rounded-lg px-4 py-2 flex-1" value={name} onChange={e=>setName(e.target.value)} placeholder="Agent name"/>
        <input className="border rounded-lg px-4 py-2 flex-1" value={desc} onChange={e=>setDesc(e.target.value)} placeholder="Description"/>
        <button className="bg-indigo-600 text-white px-4 py-2 rounded-lg flex items-center gap-2 hover:bg-indigo-700" onClick={create}>
          <Plus size={18}/> Create
        </button>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {agents.map(a => (
          <div key={a.id} className="bg-white p-5 rounded-xl border border-gray-200">
            <h3 className="font-semibold">{a.name}</h3>
            <p className="text-sm text-gray-500">{a.description}</p>
            <button className="mt-4 w-full bg-indigo-600 text-white py-2 rounded-lg text-sm hover:bg-indigo-700" onClick={()=>{}}>Run</button>
          </div>
        ))}
      </div>
    </div>
  )
}
