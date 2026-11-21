export interface Agent {
  id: number
  name: string
  description?: string
  system_prompt?: string
  model: string
  temperature?: number
  is_active: boolean
  created_at: string
  updated_at?: string
}
export interface Execution {
  id: number
  agent_id: number
  input_text?: string
  status: string
  output_text?: string
  created_at: string
  updated_at?: string
}
export interface Event {
  id: number
  execution_id: number
  type: string
  content: string
  created_at: string
}
export interface Approval {
  id: number
  execution_id: number
  action: string
  status: string
  created_at: string
  decided_at?: string
}
export interface Usage {
  total_agents: number
  total_executions: number
  total_evaluations: number
}
