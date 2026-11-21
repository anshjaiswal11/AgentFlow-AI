import { Button } from "./Button"
export default function AgentCard({ agent, onRun }) {
  return (
    <div className="bg-white p-5 rounded-xl border border-gray-200 shadow-sm">
      <h3 className="font-semibold text-gray-900">{agent.name}</h3>
      <p className="text-sm text-gray-500 mt-1">{agent.description || "No description"}</p>
      <p className="text-xs text-gray-400 mt-3">{agent.model}</p>
      <div className="mt-4 flex gap-2">
        <Button onClick={onRun} variant="primary">Run</Button>
      </div>
    </div>
  )
}
