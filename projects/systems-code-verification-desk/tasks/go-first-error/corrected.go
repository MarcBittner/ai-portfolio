package solution

// FetchAll runs fetch for every id in parallel and returns the first error.
func FetchAll(ids []int, fetch func(int) (string, error)) ([]string, error) {
	type result struct {
		i   int
		val string
		err error
	}
	// Buffered, so late senders finish even after an early return.
	results := make(chan result, len(ids))
	for i, id := range ids {
		go func(i, id int) {
			v, err := fetch(id)
			results <- result{i, v, err}
		}(i, id)
	}
	out := make([]string, len(ids))
	for range ids {
		r := <-results
		if r.err != nil {
			return nil, r.err
		}
		out[r.i] = r.val
	}
	return out, nil
}
