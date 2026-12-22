export interface Sponsorship {
  id: number
  sponsor: string
  title: string
  lead_goal: number
  delivered: number
  stuck: number
  waiting: number
  not_qualified: number
  expected: number
  days_left: number
  state: 'goal met' | 'on pace' | 'behind: tickets' | 'behind: demand'
}

export interface Lead {
  id: number
  email: string
  first_name: string
  last_name: string
  organisation: string
  state: string
  job_function: string
  status: string
  attempts: number
  salesforce_id: string | null
  error_code: string | null
  error_message: string | null
  error_field: string | null
  sponsor?: string
}

export interface Desk {
  sponsorships: Sponsorship[]
  tickets: Lead[]
  synced: Lead[]
}

export interface Article {
  id: number
  title: string
  summary: string
  body: string | null
  published: boolean
  sponsor: string | null
}

export interface Session {
  user: { email: string; first_name: string; role: 'staff' | 'reader' } | null
  options: { org_types: string[]; states: string[]; job_functions: string[] }
}
