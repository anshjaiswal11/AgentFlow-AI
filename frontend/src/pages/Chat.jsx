import { useState, useEffect, useRef } from "react"
import { get, post, del } from "../services/api"
import { Bot, Send, Plus, Trash2, Clock, Sparkles, AlertCircle, ChevronDown, ChevronUp, User } from "lucide-react"

export default function Chat() {
  const [agents, setAgents] = useState([])
  const [selectedAgentId, setSelectedAgentId] = useState("")
  const [sessions, setSessions] = useState([])
  const [sessionId, setSessionId] = useState("")
  const [messages, setMessages] = useState([])
  const [input, setInput] = useState("")
  const [isLoading, setIsLoading] = useState(false)
  const [error, setError] = useState("")
  const [expandedTraceId, setExpandedTraceId] = useState(null)
  const [traceDetails, setTraceDetails] = useState({})
  const messagesEndRef = useRef(null)

  // Load agents and sessions on mount
  useEffect(() => {
    loadAgents()
    loadSessions()
  }, [])

  // Auto-scroll when messages change
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" })
  }, [messages, isLoading])

  async function loadAgents() {
    try {
      const res = await get("/agents")
      const agentList = Array.isArray(res) ? res : res.agents || res.items || []
      setAgents(agentList)
      if (agentList.length > 0 && !selectedAgentId) {
        setSelectedAgentId(agentList[0].id)
      }
    } catch (err) {
      console.error("Failed to load agents:", err)
    }
  }

  async function loadSessions() {
    try {
      const res = await get("/chat/sessions")
      setSessions(Array.isArray(res) ? res : [])
    } catch (err) {
      console.error("Failed to load sessions:", err)
    }
  }

  async function selectSession(sess) {
    setSessionId(sess.session_id)
    setSelectedAgentId(sess.agent_id)
    try {
      const res = await get(`/chat/sessions/${sess.session_id}`)
      setMessages(res.messages || [])
    } catch (err) {
      console.error("Failed to fetch session messages:", err)
    }
  }

  function startNewChat() {
    setSessionId("")
    setMessages([])
    setError("")
  }

  async function deleteSession(sessId, e) {
    e.stopPropagation()
    try {
      await del(`/chat/sessions/${sessId}`)
      setSessions((prev) => prev.filter((s) => s.session_id !== sessId))
      if (sessionId === sessId) {
        startNewChat()
      }
    } catch (err) {
      console.error("Failed to delete session:", err)
    }
  }

  async function sendMessage(e) {
    if (e) e.preventDefault()
    if (!input.trim() || isLoading) return
    if (!selectedAgentId) {
      setError("Please select an agent to talk with.")
      return
    }

    const userText = input.trim()
    setInput("")
    setError("")

    // Optimistically add user message
    const tempUserMsg = {
      role: "user",
      content: userText,
      timestamp: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, tempUserMsg])
    setIsLoading(true)

    try {
      const res = await post("/chat/message", {
        agent_id: selectedAgentId,
        session_id: sessionId || undefined,
        message: userText,
      })

      setSessionId(res.session_id)
      setMessages(res.history || [])
      loadSessions()
    } catch (err) {
      console.error("Chat error:", err)
      setError(err.message || "Failed to get response from agent.")
    } finally {
      setIsLoading(false)
    }
  }

  async function toggleTrace(executionId) {
    if (expandedTraceId === executionId) {
      setExpandedTraceId(null)
      return
    }
    setExpandedTraceId(executionId)
    if (!traceDetails[executionId]) {
      try {
        const data = await get(`/executions/${executionId}`)
        setTraceDetails((prev) => ({ ...prev, [executionId]: data }))
      } catch (err) {
        console.error("Failed to load execution trace:", err)
      }
    }
  }

  const currentAgent = agents.find((a) => a.id === selectedAgentId)

  return (
    <div className="flex h-screen bg-gray-50 overflow-hidden">
      {/* Sessions & Agent Sidebar */}
      <div className="w-80 bg-white border-r border-gray-200 flex flex-col h-full">
        {/* Header */}
        <div className="p-4 border-b border-gray-100 flex items-center justify-between">
          <h2 className="text-sm font-bold uppercase tracking-wider text-gray-500">Conversations</h2>
          <button
            onClick={startNewChat}
            className="flex items-center gap-1.5 text-xs bg-indigo-50 text-indigo-600 hover:bg-indigo-100 px-3 py-1.5 rounded-lg font-semibold transition"
          >
            <Plus className="w-3.5 h-3.5" /> New Chat
          </button>
        </div>

        {/* Agent Picker */}
        <div className="p-4 border-b border-gray-100 bg-gray-50/50">
          <label className="block text-xs font-semibold text-gray-500 mb-1.5 uppercase tracking-wider">
            Active Agent
          </label>
          <select
            value={selectedAgentId}
            onChange={(e) => setSelectedAgentId(e.target.value)}
            className="w-full text-sm bg-white border border-gray-200 rounded-xl px-3 py-2 font-medium text-gray-800 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          >
            {agents.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name}
              </option>
            ))}
          </select>
          {currentAgent && (
            <p className="text-[11px] text-gray-400 mt-1 line-clamp-2">
              {currentAgent.description || "General purpose assistant"}
            </p>
          )}
        </div>

        {/* Saved Sessions List */}
        <div className="flex-1 overflow-y-auto p-3 space-y-1.5">
          {sessions.length === 0 ? (
            <div className="text-center py-8 text-xs text-gray-400">
              No saved conversations yet.<br />Start talking to save your thread.
            </div>
          ) : (
            sessions.map((sess) => {
              const isActive = sess.session_id === sessionId
              return (
                <div
                  key={sess.session_id}
                  onClick={() => selectSession(sess)}
                  className={`p-3 rounded-xl cursor-pointer text-xs transition flex items-center justify-between group ${
                    isActive
                      ? "bg-indigo-50 border border-indigo-200 text-indigo-900"
                      : "hover:bg-gray-100 border border-transparent text-gray-700"
                  }`}
                >
                  <div className="flex-1 min-w-0 pr-2">
                    <div className="font-semibold truncate text-[13px]">{sess.last_message || "Chat"}</div>
                    <div className="text-[11px] text-gray-400 mt-0.5 flex items-center gap-1.5">
                      <span>{sess.agent_name}</span>
                      <span>·</span>
                      <span>{sess.message_count} msgs</span>
                    </div>
                  </div>
                  <button
                    onClick={(e) => deleteSession(sess.session_id, e)}
                    className="opacity-0 group-hover:opacity-100 text-gray-400 hover:text-red-500 p-1 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              )
            })
          )}
        </div>
      </div>

      {/* Main Chat Thread Area */}
      <div className="flex-1 flex flex-col h-full bg-white">
        {/* Top Chat Bar */}
        <div className="p-4 border-b border-gray-200 flex items-center justify-between bg-white/80 backdrop-blur z-10">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-sm">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold text-gray-900 text-sm">
                {currentAgent ? currentAgent.name : "Select an Agent"}
              </h3>
              <div className="flex items-center gap-2 text-[11px] text-gray-400">
                <span className="flex items-center gap-1 text-emerald-600 font-medium">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-500"></span> Online
                </span>
                <span>·</span>
                <span>Multi-turn Memory Enabled</span>
              </div>
            </div>
          </div>
          {sessionId && (
            <span className="text-[11px] font-mono text-gray-400 bg-gray-100 px-2.5 py-1 rounded-full">
              Session: #{sessionId.slice(0, 10)}
            </span>
          )}
        </div>

        {/* Error Banner */}
        {error && (
          <div className="m-4 mb-0 bg-red-50 border border-red-200 text-red-700 px-4 py-2.5 rounded-xl text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Message Thread */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center p-8 max-w-lg mx-auto">
              <div className="w-14 h-14 rounded-2xl bg-indigo-50 text-indigo-600 flex items-center justify-center mb-4">
                <Sparkles className="w-7 h-7" />
              </div>
              <h3 className="text-lg font-bold text-gray-800 mb-1">
                Start a Conversation with {currentAgent ? currentAgent.name : "your Agent"}
              </h3>
              <p className="text-xs text-gray-500 mb-6">
                Ask questions, build code, run calculations, and follow up anytime. The agent remembers your conversation context across turns!
              </p>
              <div className="grid grid-cols-1 gap-2 w-full text-left">
                {[
                  "Build a modern luxury salon website with trending animations",
                  "Calculate (45 * 12) + 150 using your calculator tool",
                  "Research top AI companies in 2025 and list their breakthroughs",
                ].map((prompt, i) => (
                  <button
                    key={i}
                    onClick={() => {
                      setInput(prompt)
                    }}
                    className="p-3 rounded-xl border border-gray-200 hover:border-indigo-300 hover:bg-indigo-50/50 text-xs text-gray-700 transition"
                  >
                    "{prompt}"
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, idx) => {
              const isUser = m.role === "user"
              return (
                <div
                  key={idx}
                  className={`flex gap-3 max-w-3xl ${isUser ? "ml-auto justify-end" : "mr-auto justify-start"}`}
                >
                  {!isUser && (
                    <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white flex-shrink-0 text-xs font-bold mt-1 shadow-sm">
                      <Bot className="w-4 h-4" />
                    </div>
                  )}

                  <div className={`space-y-1.5 ${isUser ? "items-end" : "items-start"}`}>
                    <div
                      className={`p-4 rounded-2xl text-sm leading-relaxed whitespace-pre-wrap ${
                        isUser
                          ? "bg-indigo-600 text-white rounded-tr-sm shadow-sm"
                          : "bg-gray-100 text-gray-900 border border-gray-200 rounded-tl-sm font-sans"
                      }`}
                    >
                      {m.content}
                    </div>

                    {/* Reasoning Trace Expander for Agent replies */}
                    {!isUser && m.execution_id && (
                      <div className="pt-1">
                        <button
                          onClick={() => toggleTrace(m.execution_id)}
                          className="text-[11px] font-semibold text-indigo-600 hover:text-indigo-800 flex items-center gap-1"
                        >
                          {expandedTraceId === m.execution_id ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                          {expandedTraceId === m.execution_id ? "Hide ReAct Reasoning Trace" : "View ReAct Reasoning Trace"}
                        </button>

                        {expandedTraceId === m.execution_id && (
                          <div className="mt-2 p-3 bg-gray-50 border border-gray-200 rounded-xl text-xs font-mono space-y-2">
                            <div className="font-bold text-gray-500 uppercase tracking-wider text-[10px]">
                              ReAct Trace (Execution #{m.execution_id.slice(0, 8)})
                            </div>
                            {traceDetails[m.execution_id]?.steps?.map((st) => (
                              <div key={st.id} className="p-2 bg-white rounded-lg border border-gray-100">
                                <div className="text-indigo-600 font-bold text-[11px]">
                                  Step {st.step_number}: {st.step_type} ({st.duration_ms}ms)
                                </div>
                                <div className="text-gray-700 text-[11px] whitespace-pre-wrap mt-0.5">{st.content}</div>
                                {st.tool_name && (
                                  <div className="mt-1 text-[10px] text-gray-500">
                                    Tool: <strong>{st.tool_name}</strong> | Output: {st.tool_output}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {isUser && (
                    <div className="w-8 h-8 rounded-lg bg-gray-200 flex items-center justify-center text-gray-600 flex-shrink-0 text-xs font-bold mt-1">
                      <User className="w-4 h-4" />
                    </div>
                  )}
                </div>
              )
            })
          )}

          {/* Thinking / Running indicator */}
          {isLoading && (
            <div className="flex gap-3 max-w-xl mr-auto items-center text-xs text-gray-500">
              <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white flex-shrink-0">
                <Bot className="w-4 h-4 animate-spin" />
              </div>
              <div className="p-3 bg-gray-100 rounded-2xl border border-gray-200 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-indigo-600 animate-ping"></span>
                <span>Agent is reasoning and executing tools...</span>
              </div>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>

        {/* Follow-up Message Input Form */}
        <div className="p-4 border-t border-gray-200 bg-white">
          <form onSubmit={sendMessage} className="flex gap-3 max-w-4xl mx-auto">
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Type your message or follow-up instruction (e.g. 'Now change the color to dark gold')..."
              disabled={isLoading}
              className="flex-1 bg-gray-50 border border-gray-300 rounded-xl px-4 py-3 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:bg-white transition"
            />
            <button
              type="submit"
              disabled={isLoading || !input.trim()}
              className="bg-indigo-600 text-white px-5 py-3 rounded-xl font-semibold text-sm flex items-center gap-2 hover:bg-indigo-700 transition disabled:opacity-50 shadow-sm"
            >
              <Send className="w-4 h-4" />
              <span>Send</span>
            </button>
          </form>
        </div>
      </div>
    </div>
  )
}
