package outreach

import (
	"context"
	"fmt"
	"sync"
	"time"
)

// Job is one outbound outreach: an SMS to a member or a tool call to a partner.
type Job struct {
	ID        string `json:"id"`
	Kind      string `json:"kind"`
	Member    string `json:"member"`
	Body      string `json:"body"`
	MessageID int    `json:"message_id"`
}

type Message struct {
	Job           Job
	ReceiptHandle string
	ReceiveCount  int
}

// Queue has the shape of an SQS standard queue: at-least-once delivery, a visibility
// timeout, receipt handles, and a dead-letter queue after MaxReceives.
type Queue interface {
	Send(ctx context.Context, j Job) error
	Receive(ctx context.Context, max int) ([]Message, error)
	Delete(ctx context.Context, receiptHandle string) error
	Stats() QueueStats
}

type QueueStats struct {
	Visible  int `json:"visible"`
	InFlight int `json:"in_flight"`
	Dead     int `json:"dead_letter"`
}

type entry struct {
	job       Job
	receives  int
	invisible time.Time
	handle    string
}

type MemQueue struct {
	mu          sync.Mutex
	entries     []*entry
	dead        []Job
	visibility  time.Duration
	maxReceives int
	seq         int
	now         func() time.Time
}

func NewMemQueue(visibility time.Duration, maxReceives int) *MemQueue {
	return &MemQueue{visibility: visibility, maxReceives: maxReceives, now: time.Now}
}

func (q *MemQueue) Send(_ context.Context, j Job) error {
	q.mu.Lock()
	defer q.mu.Unlock()
	q.entries = append(q.entries, &entry{job: j})
	return nil
}

func (q *MemQueue) Receive(_ context.Context, max int) ([]Message, error) {
	q.mu.Lock()
	defer q.mu.Unlock()
	now := q.now()
	var out []Message
	kept := q.entries[:0]
	for _, e := range q.entries {
		if len(out) < max && !now.Before(e.invisible) {
			if e.receives >= q.maxReceives {
				q.dead = append(q.dead, e.job)
				continue
			}
			q.seq++
			e.receives++
			e.handle = fmt.Sprintf("rh-%d", q.seq)
			e.invisible = now.Add(q.visibility)
			out = append(out, Message{e.job, e.handle, e.receives})
		}
		kept = append(kept, e)
	}
	q.entries = kept
	return out, nil
}

func (q *MemQueue) Delete(_ context.Context, handle string) error {
	q.mu.Lock()
	defer q.mu.Unlock()
	for i, e := range q.entries {
		if e.handle == handle {
			q.entries = append(q.entries[:i], q.entries[i+1:]...)
			return nil
		}
	}
	return nil
}

func (q *MemQueue) Stats() QueueStats {
	q.mu.Lock()
	defer q.mu.Unlock()
	now := q.now()
	s := QueueStats{Dead: len(q.dead)}
	for _, e := range q.entries {
		if now.Before(e.invisible) {
			s.InFlight++
		} else {
			s.Visible++
		}
	}
	return s
}

type Delivery struct {
	JobID    string `json:"job_id"`
	Kind     string `json:"kind"`
	Member   string `json:"member"`
	Body     string `json:"body"`
	Attempts int    `json:"attempts"`
	Status   string `json:"status"`
	At       string `json:"at"`
}

// Worker consumes the queue. Consent is checked at send time, so an opt-out recorded after a job was
// queued still stops it. The first delivery of a partner referral fails (simulated timeout) and succeeds on redelivery.
type Worker struct {
	Q          Queue
	mu         sync.Mutex
	optedOut   map[string]bool
	done       map[string]bool
	deliveries []Delivery
	Counts     map[string]int
}

func NewWorker(q Queue) *Worker {
	return &Worker{Q: q, optedOut: map[string]bool{}, done: map[string]bool{}, Counts: map[string]int{}}
}

func (w *Worker) OptOut(member string) {
	w.mu.Lock()
	w.optedOut[member] = true
	w.mu.Unlock()
}

func (w *Worker) Reset() {
	w.mu.Lock()
	w.optedOut, w.done, w.deliveries, w.Counts = map[string]bool{}, map[string]bool{}, nil, map[string]int{}
	w.mu.Unlock()
}

func (w *Worker) record(m Message, status string) {
	w.deliveries = append([]Delivery{{m.Job.ID, m.Job.Kind, m.Job.Member, m.Job.Body, m.ReceiveCount, status, time.Now().UTC().Format("15:04:05")}}, w.deliveries...)
	if len(w.deliveries) > 30 {
		w.deliveries = w.deliveries[:30]
	}
	w.Counts[status]++
}

func (w *Worker) Poll(ctx context.Context) {
	msgs, _ := w.Q.Receive(ctx, 10)
	for _, m := range msgs {
		w.handle(ctx, m)
	}
}

func (w *Worker) handle(ctx context.Context, m Message) {
	w.mu.Lock()
	defer w.mu.Unlock()
	switch {
	case w.done[m.Job.ID]:
		_ = w.Q.Delete(ctx, m.ReceiptHandle)
	case w.optedOut[m.Job.Member] && m.Job.Kind != "opt_out_confirmation":
		w.done[m.Job.ID] = true
		w.record(m, "suppressed (opted out)")
		_ = w.Q.Delete(ctx, m.ReceiptHandle)
	case m.Job.Kind == "partner_referral" && m.ReceiveCount == 1:
		w.record(m, "failed, will retry (partner timeout)")
	default:
		w.done[m.Job.ID] = true
		w.record(m, "delivered (simulated)")
		_ = w.Q.Delete(ctx, m.ReceiptHandle)
	}
}

func (w *Worker) Snapshot() ([]Delivery, map[string]int) {
	w.mu.Lock()
	defer w.mu.Unlock()
	counts := map[string]int{}
	for k, v := range w.Counts {
		counts[k] = v
	}
	return append([]Delivery{}, w.deliveries...), counts
}

func (w *Worker) Run(ctx context.Context, every time.Duration) {
	t := time.NewTicker(every)
	defer t.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-t.C:
			w.Poll(ctx)
		}
	}
}
