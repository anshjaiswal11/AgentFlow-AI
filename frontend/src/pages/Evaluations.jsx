import { useEffect, useState } from "react"
import { get, post } from "../services/api"
export default function Evaluations() {
  const [evals, setEvals] = useState([])
  const [name, setName] = useState("")
  useEffect(() => { get("/evaluations").then(setEvals) }, [])
  async function run() {
    const e = await post("/evaluations/run", { name })
    setEvals([e, ...evals])
    setName("")
  }
  return (
    <div className="p-8">
      <h1 className="text-2xl font-bold mb-6">Evaluations</h1>
      <div className="flex gap-3 mb-6">
        <input className="border rounded-lg px-4 py-2 flex-1" value={name} onChange={e=>setName(e.target.value)} placeholder="Eval name"/>
        <button className="bg-indigo-600 text-white px-4 py-2 rounded-lg hover:bg-indigo-700" onClick={run}>Run Eval</button>
      </div>
      <div className="bg-white p-6 rounded-xl border border-gray-200">
        <table className="w-full">
          <thead>
            <tr className="text-left text-xs text-gray-500 border-b">
              <th className="pb-3">Name</th><th className="pb-3">Score</th><th className="pb-3">Date</th>
            </tr>
          </thead>
          <tbody>
            {evals.map(e => (
              <tr key={e.id} className="border-b">
                <td className="py-3">{e.name}</td>
                <td className="py-3">{e.score}</td>
                <td className="py-3 text-xs text-gray-500">{e.created_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
