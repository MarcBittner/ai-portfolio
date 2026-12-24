export interface Skill {
  name: string
  /** Other spellings of the same thing. Case counts for names that are also plain words. */
  also: string[]
  exactCase?: boolean
  /** Knowing this proves the others. Never the other way round. */
  proves?: string[]
  /** A plain phrase, not a product name, so its spelling is never swapped inside a sentence. */
  phrase?: boolean
}

const name = (n: string, also: string[] = [], proves: string[] = [], exactCase = false): Skill => ({ name: n, also, proves, exactCase })
const phrase = (n: string, ...also: string[]): Skill => ({ name: n, also, phrase: true })

export const SKILLS: Skill[] = [
  name('SQL'),
  name('PostgreSQL', ['Postgres', 'PSQL'], ['SQL']),
  name('MySQL', [], ['SQL']),
  name('SQL Server', ['MSSQL', 'T-SQL'], ['SQL']),
  name('SQLite', [], ['SQL']),
  name('BigQuery', ['Big Query'], ['SQL']),
  name('Snowflake', [], ['SQL'], true),
  name('Redshift', [], ['SQL'], true),
  name('MongoDB', ['Mongo']),
  name('Redis'),
  name('Elasticsearch', ['Elastic Search']),
  name('dbt', ['data build tool'], ['SQL']),
  name('Airflow', ['Apache Airflow'], [], true),
  name('Kafka', ['Apache Kafka']),
  name('Spark', ['PySpark', 'Apache Spark'], [], true),
  name('Tableau'),
  name('Looker', ['Looker Studio'], [], true),
  name('Power BI', ['PowerBI']),
  name('Excel', ['Microsoft Excel', 'MS Excel'], [], true),
  name('Google Sheets'),
  name('Google Analytics', ['GA4']),
  name('Python'),
  name('pandas', [], ['Python']),
  name('Django', [], ['Python']),
  name('Flask', [], ['Python'], true),
  name('FastAPI', [], ['Python']),
  name('R', [], [], true),
  name('JavaScript', ['JS', 'ECMAScript']),
  name('TypeScript', ['TS'], ['JavaScript']),
  name('Node.js', ['NodeJS', 'Node'], ['JavaScript'], true),
  name('React', ['React.js', 'ReactJS'], ['JavaScript'], true),
  name('React Native', [], ['React']),
  name('Next.js', ['NextJS'], ['React']),
  name('Vue', ['Vue.js', 'VueJS'], ['JavaScript'], true),
  name('Angular', ['AngularJS'], ['JavaScript'], true),
  name('Svelte', [], ['JavaScript'], true),
  name('Hono', [], ['JavaScript'], true),
  name('Express', ['Express.js'], ['Node.js'], true),
  name('Vite'),
  name('Drizzle', ['Drizzle ORM'], ['SQL'], true),
  name('Prisma'),
  name('Tailwind CSS', ['Tailwind', 'TailwindCSS'], ['CSS']),
  name('HTML', ['HTML5']),
  name('CSS', ['CSS3']),
  name('GraphQL'),
  name('Java', [], [], true),
  name('Spring', ['Spring Boot'], ['Java'], true),
  name('Kotlin'),
  name('Swift', [], [], true),
  name('Go', ['Golang'], [], true),
  name('Rust', [], [], true),
  name('Ruby', [], [], true),
  name('Ruby on Rails', ['Rails'], ['Ruby'], true),
  name('PHP'),
  name('C++'),
  name('C#'),
  name('.NET', ['ASP.NET']),
  name('AWS', ['Amazon Web Services']),
  name('Azure'),
  name('Google Cloud', ['GCP', 'Google Cloud Platform']),
  name('Cloudflare Workers'),
  name('Docker'),
  name('Kubernetes', ['K8s']),
  name('Terraform'),
  name('Linux'),
  name('Git', [], [], true),
  name('GitHub Actions'),
  name('Jenkins'),
  name('CI/CD', ['continuous integration']),
  name('Salesforce', ['SFDC']),
  name('HubSpot'),
  name('Zendesk'),
  name('Jira'),
  name('SAP', [], [], true),
  name('NetSuite', ['Net Suite']),
  name('QuickBooks', ['Quick Books']),
  name('Workday', [], [], true),
  name('Figma'),
  name('Photoshop', ['Adobe Photoshop']),
  name('AutoCAD', ['Auto CAD']),
  name('Epic', [], [], true),
  name('HIPAA'),
  name('GAAP'),
  name('OSHA'),
  phrase('A/B testing', 'A/B tests', 'A/B test', 'AB testing', 'split testing'),
  phrase('machine learning', 'ML'),
  phrase('data modeling', 'data modelling', 'data models'),
  phrase('data visualization', 'data visualisation'),
  phrase('ETL', 'ELT'),
  phrase('forecasting', 'forecasts', 'forecast'),
  phrase('stakeholder management'),
  phrase('project management'),
  phrase('product management'),
  phrase('inventory management'),
  phrase('account management'),
  phrase('change management'),
  phrase('vendor management'),
  phrase('customer service', 'customer support'),
  phrase('accounts payable', 'AP'),
  phrase('accounts receivable', 'AR'),
  phrase('payroll'),
  phrase('procurement', 'purchasing'),
  phrase('scheduling'),
  phrase('budgeting', 'budgets'),
  phrase('SEO', 'search engine optimization'),
  phrase('Six Sigma', 'Lean Six Sigma'),
  phrase('Scrum'),
  phrase('agile'),
]

export const SKILL = new Map(SKILLS.map((s) => [s.name, s]))

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
const bounded = (s: string, flags: string) => new RegExp(`(?<![A-Za-z0-9])${escape(s)}(?![A-Za-z0-9+#&]|\\.[a-z]|-[a-z]+ly)`, flags)

// Capitals decide for short spellings such as TS or AP, whatever the skill says.
const spellings = SKILLS.flatMap((s) =>
  [s.name, ...s.also].map((text) => ({ skill: s, text, re: bounded(text, s.exactCase || text.length <= 2 ? 'g' : 'gi') })),
).sort((a, b) => b.text.length - a.text.length)

/** The same lines are read on every keystroke, so a slow phone should scan each text once. */
export function remember<T>(work: (text: string) => T): (text: string) => T {
  const seen = new Map<string, T>()
  return (text) => {
    if (!seen.has(text)) {
      if (seen.size >= 500) seen.clear()
      seen.set(text, work(text))
    }
    return seen.get(text)!
  }
}

export interface SkillHit {
  skill: Skill
  start: number
  end: number
}

/** Every skill named in the text, longest spelling first so "React Native" is not also "React". */
export const findSkills = remember((text: string): SkillHit[] => {
  const hits: SkillHit[] = []
  for (const { skill, re } of spellings) {
    for (const m of text.matchAll(re)) {
      const [start, end] = [m.index, m.index + m[0].length]
      if (!hits.some((h) => start < h.end && h.start < end)) hits.push({ skill, start, end })
    }
  }
  return hits.sort((a, b) => a.start - b.start)
})

export function proven(names: Iterable<string>): Set<string> {
  const all = new Set<string>()
  const add = (n: string) => {
    if (all.has(n)) return
    all.add(n)
    SKILL.get(n)?.proves?.forEach(add)
  }
  for (const n of names) add(n)
  return all
}
