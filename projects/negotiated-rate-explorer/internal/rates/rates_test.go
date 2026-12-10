package rates

import "testing"

var set = Generate(120_000, 7)

func TestCompareCoversEveryPayerInOrder(t *testing.T) {
	res, ok := set.Compare(Filter{Code: "73721"})
	if !ok || len(res.Payers) != len(Payers) {
		t.Fatalf("ok=%v payers=%d", ok, len(res.Payers))
	}
	n := 0
	for i, p := range res.Payers {
		n += p.N
		if !(p.P10 <= p.P25 && p.P25 <= p.Median && p.Median <= p.P75 && p.P75 <= p.P90) {
			t.Fatalf("percentiles out of order: %+v", p)
		}
		if i > 0 && p.Median > res.Payers[i-1].Median {
			t.Fatal("payers not sorted by median")
		}
	}
	if n != res.Market.N || res.Market.N+res.Excluded != res.Scanned {
		t.Fatalf("row accounting: payers=%d market=%d excluded=%d scanned=%d", n, res.Market.N, res.Excluded, res.Scanned)
	}
}

func TestPlaceholdersAreExcluded(t *testing.T) {
	res, _ := set.Compare(Filter{Code: "80053"})
	if res.Excluded == 0 {
		t.Fatal("expected placeholder rows to be excluded")
	}
	if res.Market.P90 > 24*8 || res.Market.P10 < 24.0/8 {
		t.Fatalf("implausible value leaked into stats: %+v", res.Market)
	}
}

func TestFiltersNarrowAndUnknownValuesFail(t *testing.T) {
	all, _ := set.Compare(Filter{Code: "470"})
	west, _ := set.Compare(Filter{Code: "470", Region: "West", Plan: "PPO"})
	if west.Market.N == 0 || west.Market.N >= all.Market.N {
		t.Fatalf("filter did not narrow: %d vs %d", west.Market.N, all.Market.N)
	}
	for _, f := range []Filter{{Code: "00000"}, {Code: "470", Region: "Mars"}, {Code: "470", Plan: "X"}, {Code: "470", Payer: "Nobody"}} {
		if _, ok := set.Compare(f); ok {
			t.Fatalf("accepted %+v", f)
		}
	}
}

func TestProvidersRespectRegion(t *testing.T) {
	list, ok := set.Providers(Filter{Code: "73721", Payer: "Crestline", Region: "South"})
	if !ok || len(list) == 0 || len(list) > ProvidersPerRegion {
		t.Fatalf("ok=%v n=%d", ok, len(list))
	}
	for _, p := range list {
		if p.Region != "South" {
			t.Fatalf("wrong region: %+v", p)
		}
	}
	if _, ok := set.Providers(Filter{Code: "73721"}); ok {
		t.Fatal("payer is required")
	}
}

func TestGenerateIsDeterministic(t *testing.T) {
	a, _ := Generate(5000, 3).Compare(Filter{Code: "99213"})
	b, _ := Generate(5000, 3).Compare(Filter{Code: "99213"})
	if a.Market != b.Market {
		t.Fatal("same seed, different result")
	}
}

func TestProviderNamesAreUnique(t *testing.T) {
	seen := map[string]bool{}
	for i := 0; i < ProvidersPerRegion*len(Regions); i++ {
		if n := ProviderName(i); seen[n] {
			t.Fatal("duplicate " + n)
		} else {
			seen[n] = true
		}
	}
}

func BenchmarkCompare(b *testing.B) {
	s := Generate(600_000, 7)
	for i := 0; i < b.N; i++ {
		s.Compare(Filter{Code: "73721"})
	}
}
