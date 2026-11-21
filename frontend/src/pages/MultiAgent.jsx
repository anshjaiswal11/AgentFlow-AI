import { useState, useEffect } from "react"
import { get, post } from "../services/api"
import { Network, Plus, Trash2, ArrowRight, Play, CheckCircle, Clock, Bot, Layers, Sparkles, AlertCircle } from "lucide-react"

export default function MultiAgent() {
  const [agents, setAgents] = useState([])
  const [pipelineName, setPipelineName] = useState("Collaborative Agent Team")
  const [selectedAgentIds, setSelectedAgentIds] = useState([])
  const [prompt, setPrompt] = useState("")
  const [isRunning, setIsRunning] = useState(false)
  const [error, setError] = useState("")
  const [pipelineResult, setPipelineResult] = useState(null)
  const [topology, setTopology] = useState(null)
  const [activeTab, setActiveTab] = useState("pipeline") // 'pipeline' | 'topology'

  useEffect(() => {
    loadData()
  }, [])

  async function loadData() {
    try {
      const [agRes, topRes] = await Promise.all([
        get("/agents"),
        get("/multi-agent/topology").catch(() => null),
      ])
      const agentList = Array.isArray(agRes) ? agRes : agRes.agents || agRes.items || []
      setAgents(agentList)
      setTopology(topRes)

      // Set default pipeline if agents exist
      if (agentList.length >= 2 && selectedAgentIds.length === 0) {
        setSelectedAgentIds([agentList[0].id, agentList[1].id])
      }
    } catch (err) {
      console.error("Failed to load multi-agent data:", err)
    }
  }

  function addStage() {
    if (agents.length === 0) return
    // Pick the first agent not yet in pipeline, or just the first
    const unused = agents.find((a) => !selectedAgentIds.includes(a.id))
    const toAdd = unused ? unused.id : agents[0].id
    setSelectedAgentIds((prev) => [...prev, toAdd])
  }

  function removeStage(index) {
    if (selectedAgentIds.length <= 2) {
      setError("A collaborative multi-agent pipeline requires at least 2 agents.")
      return
    }
    setError("")
    setSelectedAgentIds((prev) => prev.filter((_, i) => i !== index))
  }

  function updateStageAgent(index, agentId) {
    setSelectedAgentIds((prev) => {
      const next = [...prev]
      next[index] = agentId
      return next
    })
  }

  async function runPipeline(e) {
    if (e) e.preventDefault()
    if (selectedAgentIds.length < 2) {
      setError("Please connect at least 2 agents in the pipeline.")
      return
    }
    if (!prompt.trim()) {
      setError("Please specify the project instructions for the multi-agent team.")
      return
    }

    try {
      setIsRunning(true)
      setError("")
      setPipelineResult(null)

      const res = await post("/multi-agent/pipeline", {
        pipeline_name: pipelineName,
        agent_ids: selectedAgentIds,
        initial_prompt: prompt.trim(),
      })

      setPipelineResult(res)
    } catch (err) {
      console.error("Multi-agent pipeline failed:", err)
      setError(err.message || "Pipeline execution failed.")
    } finally {
      setIsRunning(false)
    }
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-gray-900 flex items-center gap-2.5">
            <Network className="w-8 h-8 text-indigo-600" /> Multi-Agent Collaboration
          </h1>
          <p className="text-gray-500 mt-1">
            Connect one agent with multiple agents, build staged pipelines, and orchestrate multi-agent swarms.
          </p>
        </div>

        {/* Tab Toggle */}
        <div className="flex bg-gray-100 p-1 rounded-xl text-xs font-semibold">
          <button
            onClick={() => setActiveTab("pipeline")}
            className={`px-4 py-2 rounded-lg transition flex items-center gap-1.5 ${
              activeTab === "pipeline" ? "bg-white text-indigo-600 shadow-sm" : "text-gray-600 hover:text-gray-900"
            }`}
          >
            <Layers className="w-4 h-4" /> Pipeline Chaining
          </button>
          <button
            onClick={() => setActiveTab("topology")}
            className={`px-4 py-2 rounded-lg transition flex items-center gap-1.5 ${
              activeTab === "topology" ? "bg-white text-indigo-600 shadow-sm" : "text-gray-600 hover:text-gray-900"
            }`}
          >
            <Network className="w-4 h-4" /> Workspace Topology
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-6 bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-xl flex items-center gap-3 text-sm">
          <AlertCircle className="w-5 h-5 flex-shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {activeTab === "pipeline" ? (
        <div className="space-y-8">
          {/* Pipeline Configuration Card */}
          <div className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm">
            <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
              <Layers className="w-5 h-5 text-indigo-600" /> Staged Multi-Agent Pipeline
            </h2>

            {/* Stages Visual Connector */}
            <div className="mb-6">
              <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-3">
                Agent Chain Sequence ({selectedAgentIds.length} Agents)
              </label>

              <div className="flex flex-wrap items-center gap-3">
                {selectedAgentIds.map((aid, idx) => {
                  const agentObj = agents.find((a) => a.id === aid)
                  return (
                    <div key={idx} className="flex items-center gap-2">
                      <div className="p-3.5 bg-gray-50 border border-gray-200 rounded-xl flex items-center gap-3 shadow-xs">
                        <span className="w-6 h-6 rounded-full bg-indigo-600 text-white font-bold text-xs flex items-center justify-center">
                          {idx + 1}
                        </span>
                        <div>
                          <select
                            value={aid}
                            onChange={(e) => updateStageAgent(idx, e.target.value)}
                            className="text-xs font-semibold bg-white border border-gray-300 rounded-lg px-2.5 py-1 text-gray-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                          >
                            {agents.map((a) => (
                              <option key={a.id} value={a.id}>
                                {a.name}
                              </option>
                            ))}
                          </select>
                          <div className="text-[10px] text-gray-400 mt-0.5">
                            {agentObj?.description ? agentObj.description.slice(0, 35) + "..." : "Specialist Agent"}
                          </div>
                        </div>
                        {selectedAgentIds.length > 2 && (
                          <button
                            type="button"
                            onClick={() => removeStage(idx)}
                            className="text-gray-400 hover:text-red-500 transition p-1"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>

                      {idx < selectedAgentIds.length - 1 && (
                        <ArrowRight className="w-5 h-5 text-indigo-400 flex-shrink-0 animate-pulse" />
                      )}
                    </div>
                  )
                })}

                <button
                  type="button"
                  onClick={addStage}
                  className="p-3 border-2 border-dashed border-gray-300 hover:border-indigo-400 rounded-xl text-xs font-semibold text-gray-500 hover:text-indigo-600 flex items-center gap-1.5 transition"
                >
                  <Plus className="w-4 h-4" /> Add Agent Stage
                </button>
              </div>
            </div>

            {/* Prompt & Run Form */}
            <form onSubmit={runPipeline} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
                  Project Prompt for Multi-Agent Team
                </label>
                <textarea
                  rows={3}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="e.g. Research top 3 modern hair styling trends for 2025 and build a complete HTML showcase website incorporating those trends..."
                  required
                  className="w-full border border-gray-300 rounded-xl p-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                />
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={isRunning}
                  className="bg-indigo-600 text-white px-6 py-2.5 rounded-xl font-bold text-sm flex items-center gap-2 hover:bg-indigo-700 transition disabled:opacity-50 shadow-sm"
                >
                  <Play className="w-4 h-4" />
                  {isRunning ? "Orchestrating Multi-Agent Team..." : "Execute Multi-Agent Pipeline"}
                </button>
              </div>
            </form>
          </div>

          {/* Running State */}
          {isRunning && (
            <div className="p-8 bg-indigo-50/50 rounded-2xl border border-indigo-100 text-center space-y-3">
              <div className="flex items-center justify-center gap-2 text-indigo-600 font-bold text-sm">
                <Sparkles className="w-5 h-5 animate-spin" />
                <span>Agents are collaborating and passing context across stages...</span>
              </div>
              <p className="text-xs text-gray-500 max-w-md mx-auto">
                Each agent executes its ReAct loop, calls specialized tools, and streams its completed deliverable to the next agent.
              </p>
            </div>
          )}

          {/* Pipeline Results Display */}
          {pipelineResult && (
            <div className="space-y-6">
              <div className="flex items-center justify-between">
                <h3 className="text-xl font-bold text-gray-900 flex items-center gap-2">
                  <CheckCircle className="w-6 h-6 text-emerald-600" /> Pipeline Completed ({pipelineResult.total_duration_ms}ms)
                </h3>
                <span className="text-xs font-mono text-gray-400">ID: #{pipelineResult.pipeline_id}</span>
              </div>

              {/* Stage Cards */}
              <div className="space-y-4">
                {pipelineResult.stages.map((st) => (
                  <div key={st.stage_number} className="bg-white p-5 rounded-2xl border border-gray-200 shadow-sm">
                    <div className="flex items-center justify-between mb-3 border-b border-gray-100 pb-2.5">
                      <div className="flex items-center gap-2.5">
                        <span className="w-6 h-6 rounded-full bg-emerald-100 text-emerald-800 text-xs font-bold flex items-center justify-center">
                          ✓ {st.stage_number}
                        </span>
                        <h4 className="font-bold text-gray-900 text-sm">{st.agent_name}</h4>
                        <span className="text-[11px] text-gray-400 bg-gray-50 px-2 py-0.5 rounded-full">
                          {st.agent_role}
                        </span>
                      </div>
                      <span className="text-xs font-mono text-gray-400">{st.duration_ms}ms</span>
                    </div>

                    <div className="bg-gray-50 p-4 rounded-xl text-xs font-mono text-gray-800 whitespace-pre-wrap max-h-60 overflow-y-auto border border-gray-100">
                      {st.stage_output}
                    </div>
                  </div>
                ))}
              </div>

              {/* Final Consolidated Output */}
              <div className="bg-white p-6 rounded-2xl border-2 border-indigo-200 shadow-md">
                <div className="flex items-center justify-between mb-3">
                  <h4 className="font-bold text-gray-900 text-base flex items-center gap-2">
                    <Sparkles className="w-5 h-5 text-indigo-600" /> Final Deliverable from Multi-Agent Team
                  </h4>
                  <button
                    onClick={() => navigator.clipboard.writeText(pipelineResult.final_output)}
                    className="text-xs bg-indigo-50 text-indigo-700 px-3 py-1 rounded-lg font-semibold hover:bg-indigo-100 transition"
                  >
                    Copy Output
                  </button>
                </div>
                <div className="p-4 bg-gray-900 text-emerald-400 rounded-xl text-xs font-mono whitespace-pre-wrap max-h-96 overflow-y-auto">
                  {pipelineResult.final_output}
                </div>
              </div>
            </div>
          )}
        </div>
      ) : (
        /* Workspace Topology View */
        <div className="bg-white p-6 rounded-2xl border border-gray-200 shadow-sm space-y-6">
          <div>
            <h2 className="text-lg font-bold text-gray-900 mb-1">Agent Workspace Topology</h2>
            <p className="text-xs text-gray-500">
              Overview of all active agents in your private workspace, their tools, models, and delegation connections.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {topology?.agents?.map((node) => (
              <div key={node.id} className="p-5 bg-gray-50 rounded-2xl border border-gray-200 space-y-3">
                <div className="flex items-start justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center font-bold text-xs">
                      <Bot className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="font-bold text-gray-900 text-sm">{node.name}</h4>
                      <span className="text-[11px] font-mono text-gray-400">{node.model}</span>
                    </div>
                  </div>
                </div>

                <p className="text-xs text-gray-600 line-clamp-2">
                  {node.description || "General purpose agent"}
                </p>

                <div>
                  <div className="text-[10px] font-bold uppercase text-gray-400 tracking-wider mb-1.5">
                    Equipped Tools ({node.tools.length})
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {node.tools.map((t) => (
                      <span
                        key={t}
                        className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${
                          t === "delegate_agent"
                            ? "bg-purple-100 text-purple-700 font-bold"
                            : "bg-gray-200 text-gray-700"
                        }`}
                      >
                        {t === "delegate_agent" ? "⚡ delegate_agent" : t}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
