import type { LineKind, Origin } from '../core/types.ts'

interface SampleLine {
  key: string
  kind: LineKind
  job: string | null
  text: string
}

/** Everything here is invented. */
export const RESUME: SampleLine[] = [
  { key: 'summary', kind: 'summary', job: null, text: 'Data analyst with 6 years in retail and parcel delivery.' },
  { key: 'carrier', kind: 'role', job: 'carrier', text: 'Data Analyst, regional parcel carrier, 2021 to present' },
  { key: 'late', kind: 'bullet', job: 'carrier', text: 'Cut late deliveries by 40% by rebuilding the depot staffing report in SQL and Tableau' },
  { key: 'move', kind: 'bullet', job: 'carrier', text: 'Helped move 12 weekly reports from Excel to dbt models on Postgres' },
  { key: 'review', kind: 'bullet', job: 'carrier', text: 'Ran the Monday review with 5 depot managers' },
  { key: 'furniture', kind: 'role', job: 'furniture', text: 'Reporting Analyst, furniture retailer, 2019 to 2021' },
  { key: 'stock', kind: 'bullet', job: 'furniture', text: 'Built a stock forecast in Python that lowered overstock by nearly $300k a year' },
  { key: 'requests', kind: 'bullet', job: 'furniture', text: 'Answered about 25 data requests a week from store teams' },
  { key: 'skills', kind: 'skills', job: null, text: 'SQL, Postgres, Tableau, Excel, Python, dbt, Looker' },
  { key: 'degree', kind: 'education', job: null, text: 'BSc Statistics, 2019' },
]

interface SampleCopy {
  title: string
  employer: string
  posting: string
  sentDaysAgo?: number
  lines: Record<string, [Origin, string]>
}

export const COPIES: SampleCopy[] = [
  {
    title: 'Senior data analyst',
    employer: 'Online grocer',
    posting: `Senior data analyst, online grocer

You need
- Strong SQL on PostgreSQL
- dbt models in production
- Airflow to run them every night
- Clear reporting in Tableau

Nice to have
- Looker
- Python`,
    lines: {
      summary: ['app', 'Data analyst with 6 years in retail and delivery, working in SQL, dbt and Tableau.'],
      late: ['app', 'Cut late deliveries by 40% with a depot staffing report in SQL and Tableau'],
      move: ['app', 'Led the move of 12 weekly reports to dbt and Airflow on PostgreSQL'],
      stock: ['app', 'Built a Looker and Python stock forecast that lowered overstock by nearly $300k a year'],
      skills: ['app', 'SQL, PostgreSQL, dbt, Tableau, Looker, Python'],
    },
  },
  {
    title: 'Operations analyst',
    employer: 'Freight broker',
    posting: `Operations analyst, freight broker

Requirements
- SQL and Excel every day
- Dashboards in Tableau or Power BI
- Some forecasting

Bonus
- Python`,
    lines: {
      late: ['app', 'Rebuilt the depot staffing report in SQL and Tableau, cutting late deliveries by 40%'],
      move: ['app', 'Helped move 12 weekly Excel reports to dbt'],
      skills: ['app', 'SQL, Excel, Tableau, Python'],
    },
  },
  {
    title: 'Scheduling data analyst',
    employer: 'Hospital group',
    posting: `Scheduling data analyst, hospital group

What you need
- SQL
- Tableau
- Experience with scheduling or staffing data
- HIPAA training is a plus`,
    lines: {
      late: ['you', 'My staffing report showed where shifts ran short, and late deliveries fell 40%'],
      requests: ['you', 'Answered about 25 data requests a week from people on the shop floor'],
      skills: ['app', 'SQL, Tableau, Excel, Python'],
    },
  },
  {
    title: 'Business analyst',
    employer: 'City transit agency',
    sentDaysAgo: 9,
    posting: `Business analyst, city transit agency

You need
- SQL
- Excel
- Tableau

Preferred
- Python`,
    lines: {
      late: ['app', 'Cut late deliveries by 40% by rebuilding a staffing report in SQL and Tableau'],
      skills: ['app', 'SQL, Excel, Tableau, Python'],
    },
  },
]
