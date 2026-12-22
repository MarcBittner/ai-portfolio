package sync

// The first draft of the worker, the way a coding agent tends to write it: right on the happy path.

func draftSync(r *run) {
	snapshot := r.desired()
	batches := chunk(snapshot, BatchSize)
	for i := r.checkpoint; i < len(batches); i++ {
		r.checkpoint = i + 1 // saved before the send
		if r.crashes(i) {
			draftSync(r)
			return
		}
		r.ch.Add("", batches[i])
		if r.timesOut(i) {
			r.ch.Add("", batches[i])
		}
		r.between(i)
	}
}

// draftLateBatch is a batch from the previous run that is still on the queue when it arrives.
func draftLateBatch(r *run, batch []string, _ int) {
	r.ch.Add("", batch)
}
