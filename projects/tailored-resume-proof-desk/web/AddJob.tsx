import { useState } from 'react'
import { readPosting } from '../src/core/score.ts'

export function AddJob({ busy, add }: { busy: boolean; add: (job: { title: string; employer: string; posting: string }) => Promise<void> }) {
  const [job, setJob] = useState({ title: '', employer: '', posting: '' })
  const set = (k: keyof typeof job) => (e: { target: { value: string } }) => setJob({ ...job, [k]: e.target.value })
  const terms = readPosting(job.posting)
  return (
    <form className="add" onSubmit={(e) => { e.preventDefault(); void add(job) }}>
      <h2>Add a job posting</h2>
      <p>You get a copy of the sample resume in the posting's own spelling, with a score.</p>
      <label>Job title<input required maxLength={80} value={job.title} onChange={set('title')} /></label>
      <label>Employer<input required maxLength={80} value={job.employer} onChange={set('employer')} /></label>
      <label>Posting text<textarea required rows={12} maxLength={8000} value={job.posting} onChange={set('posting')} /></label>
      {job.posting.trim() && <p className="hint">{terms.length ? `Asks for: ${terms.map((t) => t.shown).join(', ')}` : 'No skill found in this text yet.'}</p>}
      <button className="primary" disabled={busy}>Make a tailored copy</button>
    </form>
  )
}
