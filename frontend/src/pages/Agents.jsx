import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { get, post } from "../services/api"
import { Plus, Bot, Wrench, Sparkles, AlertCircle, CheckCircle } from "lucide-react"

const AVAILABLE_TOOLS = [
  { id: "calculator", label: "Calculator" },
  { id: "web_search", label: "Web Search" },
  { id: "file_reader", label: "File Reader" },
  { id: "csv_analyzer", label: "CSV Analyzer" },
  { id: "db_query", label: "DB Query" },
]

const MODELS = [
  // Groq Free Tier
  { id: "llama-3.1-8b-instant", label: "Groq: Llama 3.1 8B Instant (Free)" },
  { id: "mixtral-8x7b-32768", label: "Groq: Mixtral 8x7B (Free)" },
  // OpenRouter Free Models
  { id: "google/gemma-4-31b-it:free", label: "Google: Gemma 4 31B IT (Free)" },
  { id: "google/gemma-4-26b-a4b-it:free", label: "Google: Gemma 4 26B A4B IT (Free)" },
  { id: "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", label: "NVIDIA: Nemotron 3 Nano Omni 30B Reasoning (Free)" },
  { id: "nvidia/nemotron-3-ultra-550b-a55b:free", label: "NVIDIA: Nemotron 3 Ultra 550B (Free)" },
  { id: "nvidia/nemotron-3-embed-1b:free", label: "NVIDIA: Nemotron 3 Embed 1B (Free)" },
  { id: "fish-audio/s2.1-pro-free:free", label: "Fish Audio: S2.1 Pro (Free)" },
  { id: "nvidia/nemotron-3.5-lightning:free", label: "NVIDIA: Nemotron 3.5 Lightning (Free)" },
  { id: "respan/span-01-lite:free", label: "Respan: Span-01 Lite (Free)" },
  { id: "nvidia/nemotron-3.5-super-vl:free", label: "NVIDIA: Nemotron 3.5 Super VL (Free)" },
  { id: "nvidia/nemotron-3.5-embed-8b:free", label: "NVIDIA: Nemotron 3.5 Embed 8B (Free)" },
  { id: "recursive/flint-v1.0:free", label: "Recursive: Flint v1.0 (Free)" },
  { id: "heygen/heygen-voice-1-turbo:free", label: "HeyGen: Voice 1 Turbo (Free)" },
  { id: "particle-ai/particle-1:free", label: "Particle AI: Particle 1 (Free)" },
  { id: "liquid/lfm-3-1.7b:free", label: "Liquid: LFM 3 1.7B (Free)" },
  { id: "baidu/ernie-5.5-flash-preview:free", label: "Baidu: Ernie 5.5 Flash Preview (Free)" },
  { id: "perplexity/pplx-decider-v1.3:free", label: "Perplexity: PPLX Decider v1.3 (Free)" },
  { id: "perplexity/pplx-decider-flash-v1.3:free", label: "Perplexity: PPLX Decider Flash v1.3 (Free)" },
  { id: "inclusionai/ling-3.2-flash:free", label: "InclusionAI: Ling 3.2 Flash (Free)" },
  { id: "recraft/recraft-v4.1-flash-v2:free", label: "Recraft: Recraft v4.1 Flash v2 (Free)" },
]

const TEMPLATES = [
  {
    name: "Research Agent",
    description: "Researches questions on the web and generates synthesized reports.",
    instructions: "You are an expert research analyst. Search the web for accurate information, evaluate multiple sources, and synthesize clear, well-structured reports with citations.",
    tools: ["web_search", "calculator"],
  },
  {
    name: "Coding Agent",
    description: "Analyzes code, detects bugs, and suggests fixes.",
    instructions: "You are a senior software architect. Analyze code snippets, identify logic bugs, performance bottlenecks, and security vulnerabilities, and propose optimized solutions.",
    tools: ["file_reader", "calculator"],
  },
  {
    name: "Data Analyst Agent",
    description: "Analyzes CSV datasets and extracts key insights.",
    instructions: "You are a quantitative data analyst. Inspect uploaded datasets, perform statistical aggregations, and present actionable trends.",
    tools: ["csv_analyzer", "calculator"],
  },
  {
    name: "Database Assistant",
    description: "Executes authorized read-only SQL queries and explains database results.",
    instructions: "You are a database specialist. Translate natural language questions into safe read-only SQL queries and explain the retrieved data.",
    tools: ["db_query", "calculator"],
  },
]

export default function Agents() {
  const navigate = useNavigate()
  const [agents, setAgents] = useState([])
  const [loading, setLoading] = useState(true)
  const [name, setName] = useState("")
  const [desc, setDesc] = useState("")
  const [instructions, setInstructions] = useState("You are a helpful AI assistant.")
  const [model, setModel] = useState("llama-3.1-8b-instant")
  const [selectedTools, setSelectedTools] = useState(["calculator", "web_search"])
  const [error, setError] = useState("")
  const [success, setSuccess] = useState("")
  const [isCreating, setIsCreating] = useState(false)

  async function loadAgents() {
    try {
      setLoading(true)
      const data = await get("/agents")
      const list = Array.isArray(data) ? data : (data.agents || data.items || [])
      setAgents(list)
    } catch (err) {
      console.error("Failed to load agents:", err)
      setError("Failed to load agents list. Please check your backend connection.")
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAgents()
  }, [])

  function applyTemplate(tpl) {
    setName(tpl.name)
    setDesc(tpl.description)
    setInstructions(tpl.instructions)
    setSelectedTools(tpl.tools)
    setError("")
  }

  function toggleTool(toolId) {
    if (selectedTools.includes(toolId)) {
      setSelectedTools(selectedTools.filter((t) => t !== toolId))
    } else {
      setSelectedTools([...selectedTools, toolId])
    }
  }

  async function handleCreate(e) {
    if (e) e.preventDefault()
    if (!name.trim()) {
      setError("Please provide an agent name.")
      return
    }

    try {
      setIsCreating(true)
      setError("")
      setSuccess("")

      const payload = {
        name: name.trim(),
        description: desc.trim() || undefined,
        system_instructions: instructions.trim() || undefined,
        llm_model: model,
        tools: selectedTools,
        memory_enabled: true,
        temperature: 0.7,
        max_tokens: 2048,
        max_steps: 10,
      }

      const newAgent = await post("/agents", payload)
      setAgents((prev) => [newAgent, ...prev])
      setSuccess(`Agent "${newAgent.name}" created successfully!`)
      setName("")
      setDesc("")
      setInstructions("You are a helpful AI assistant.")
      setSelectedTools(["calculator", "web_search"])
    } catch (err) {
      console.error("Agent creation error:", err)
      setError(err.message || "Failed to create agent.")
    } finally {
      setIsCreating(false)
    }
  }

  return (
    <div className="p-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-3xl font-bold text-gray-900">AI Agents</h1>
          <p className="text-gray-500 mt-1">
            Build, configure, and manage autonomous AI agents with tools and instructions.
          </p>
        </div>
      </div>

      {/* Notifications */}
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

      {/* Builder Card */}
      <div className="bg-white rounded-2xl border border-gray-200 p-6 shadow-sm mb-10">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-gray-900 flex items-center gap-2">
            <Bot className="w-5 h-5 text-indigo-600" /> Create New Agent
          </h2>
          <span className="text-xs text-gray-400">Step 1 of Agent Lifecycle</span>
        </div>

        {/* Quick Templates */}
        <div className="mb-5">
          <label className="text-xs font-semibold uppercase tracking-wider text-gray-500 block mb-2">
            Quick Templates
          </label>
          <div className="flex flex-wrap gap-2">
            {TEMPLATES.map((tpl) => (
              <button
                key={tpl.name}
                type="button"
                onClick={() => applyTemplate(tpl)}
                className="text-xs px-3 py-1.5 rounded-lg border border-gray-200 bg-gray-50 hover:bg-indigo-50 hover:border-indigo-200 hover:text-indigo-600 font-medium transition flex items-center gap-1.5"
              >
                <Sparkles className="w-3.5 h-3.5 text-indigo-500" />
                {tpl.name}
              </button>
            ))}
          </div>
        </div>

        <form onSubmit={handleCreate} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
                Agent Name *
              </label>
              <input
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Market Research Specialist"
                required
              />
            </div>
            <div>
              <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
                Model (Free Tier)
              </label>
              <select
                className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 bg-white"
                value={model}
                onChange={(e) => setModel(e.target.value)}
              >
                {MODELS.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
              Description
            </label>
            <input
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500"
              value={desc}
              onChange={(e) => setDesc(e.target.value)}
              placeholder="What this agent specializes in..."
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-1">
              System Instructions (Prompt)
            </label>
            <textarea
              rows={2}
              className="w-full border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 font-mono"
              value={instructions}
              onChange={(e) => setInstructions(e.target.value)}
              placeholder="Instructions defining the agent's behavior and personality..."
            />
          </div>

          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-gray-500 mb-2">
              Available Tools
            </label>
            <div className="flex flex-wrap gap-2">
              {AVAILABLE_TOOLS.map((tool) => {
                const active = selectedTools.includes(tool.id)
                return (
                  <button
                    key={tool.id}
                    type="button"
                    onClick={() => toggleTool(tool.id)}
                    className={`text-xs px-3 py-1.5 rounded-lg border font-medium flex items-center gap-1.5 transition ${
                      active
                        ? "bg-indigo-600 text-white border-indigo-600"
                        : "bg-white text-gray-600 border-gray-200 hover:border-gray-300"
                    }`}
                  >
                    <Wrench className="w-3.5 h-3.5" />
                    {tool.label}
                  </button>
                )
              })}
            </div>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              type="submit"
              disabled={isCreating}
              className="bg-indigo-600 text-white px-5 py-2.5 rounded-lg font-medium text-sm flex items-center gap-2 hover:bg-indigo-700 transition disabled:opacity-50"
            >
              <Plus className="w-4 h-4" />
              {isCreating ? "Creating Agent..." : "Create Agent"}
            </button>
          </div>
        </form>
      </div>

      {/* Agents List Header */}
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold text-gray-900">Your Agents ({agents.length})</h2>
      </div>

      {/* Agents Grid */}
      {loading ? (
        <div className="text-center py-12 text-gray-400">Loading your agents...</div>
      ) : agents.length === 0 ? (
        <div className="bg-white rounded-2xl border border-dashed border-gray-300 p-12 text-center">
          <Bot className="w-12 h-12 text-gray-300 mx-auto mb-3" />
          <h3 className="font-semibold text-gray-700 mb-1">No agents found</h3>
          <p className="text-sm text-gray-400 mb-4">
            Create your first agent using the builder above or pick a template!
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {agents.map((agent) => (
            <div
              key={agent.id}
              className="bg-white rounded-2xl border border-gray-200 p-5 shadow-sm hover:shadow-md transition flex flex-col justify-between"
            >
              <div>
                <div className="flex items-start justify-between mb-2">
                  <h3 className="font-bold text-gray-900 text-base">{agent.name}</h3>
                  <span className="text-[10px] uppercase font-semibold px-2 py-0.5 rounded bg-indigo-50 text-indigo-600">
                    {agent.llm_model ? agent.llm_model.split("/").pop() : "llama-3.1"}
                  </span>
                </div>
                <p className="text-xs text-gray-500 line-clamp-2 mb-3">
                  {agent.description || "No description provided."}
                </p>

                {/* Tool Badges */}
                <div className="flex flex-wrap gap-1 mb-4">
                  {(agent.tools || []).map((t) => (
                    <span
                      key={t}
                      className="text-[10px] px-2 py-0.5 rounded bg-gray-100 text-gray-600 font-medium"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-gray-100 flex items-center justify-between">
                <span className="text-[11px] text-gray-400">
                  {agent.memory_enabled ? "🧠 Memory On" : "Memory Off"}
                </span>
                <button
                  onClick={() => navigate(`/executions?agent_id=${agent.id}`)}
                  className="bg-indigo-50 hover:bg-indigo-600 hover:text-white text-indigo-600 text-xs font-semibold px-3 py-1.5 rounded-lg transition"
                >
                  Run Agent →
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
