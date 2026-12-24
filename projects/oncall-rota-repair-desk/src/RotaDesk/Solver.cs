namespace RotaDesk;

public enum Goal { LeastChange, Fairest, Cheapest }

public record Solution(List<RotaWeek> Rota, int Holes, bool Proven, long Nodes);

/// <summary>
/// Finds the best rota by branch and bound, shift by shift. Rules about people are never bent: when no allowed person is
/// left, the seat stays empty and the client promise is counted as a hole. Holes always outweigh the goal.
/// </summary>
public static class Solver
{
    const long DefaultCap = 1_500_000;
    /// <summary>Weights in descending order: one broken promise outweighs every empty seat, one empty seat outweighs the goal.</summary>
    const double Gap = 1e6;
    const int NobodyGap = 1001, ResponseGap = 1000, EmptyGap = 10;

    readonly record struct Option(int P, int S, double Local, double HoursP, double HoursS, double LoadP, double LoadS, int Holes);

    sealed class Seen(double cost, double[] hours, double[] load)
    {
        public readonly double Cost = cost;
        public bool Beats(double c, double[] h, double[] l, bool fair)
        {
            if (Cost > c + 1e-9) return false;
            for (var i = 0; i < h.Length; i++)
                if (hours[i] > h[i] + 1e-9 || (fair && load[i] > l[i] + 1e-9)) return false;
            return true;
        }
    }

    sealed class Search
    {
        readonly Plan _p;
        readonly Goal _goal;
        readonly int _n;
        readonly long _cap;
        readonly bool[,] _night;
        readonly Option[][] _options;
        readonly double[] _rest;
        readonly double[] _spare, _hours, _load;
        readonly int[] _weeks, _nights;
        readonly Option[] _now, _best;
        readonly Dictionary<(ulong, ulong), List<Seen>> _seen = [];
        readonly bool _fair;
        double _bestCost = double.MaxValue;
        long _nodes;

        public Search(Plan p, Goal goal, long cap)
        {
            (_p, _goal, _n, _cap, _fair) = (p, goal, p.Team.Count, cap, goal == Goal.Fairest);
            var slots = p.Weeks * 2;
            _night = new bool[slots, _n];
            var free = new bool[slots, _n];
            for (var s = 0; s < slots; s++)
            {
                var shifts = Clock.Shifts(p, s / 2, s % 2);
                for (var i = 0; i < _n; i++)
                {
                    var e = p.Team[i];
                    _night[s, i] = Clock.IsNight(p, e, s / 2, s % 2);
                    free[s, i] = e.MaxWeeks > 0 && !(s < 2 && e.OnCallWeekBefore) && (!_night[s, i] || e.MaxNightWeeks > 0)
                        && shifts.All(x => Clock.InWindow(x, e.Zone, e.Window)) && !Clock.IsAway(p, e, s / 2, s % 2);
                }
            }
            _spare = [.. p.Team.Select(e => e.HoursLimit - e.SupportHours - e.ProjectHours)];
            _hours = new double[_n];
            _load = [.. p.Team.Select(e => e.LoadBefore)];
            (_weeks, _nights) = (new int[_n], new int[_n]);
            (_now, _best) = (new Option[slots], new Option[slots]);
            _options = new Option[slots][];
            _rest = new double[slots + 1];
            for (var s = slots - 1; s >= 0; s--)
            {
                var list = new List<Option>();
                if (s < p.LockedWeeks * 2)
                {
                    int Who(string? name) => p.Team.FindIndex(e => e.Name == name);
                    var worked = p.Rota[s / 2][s % 2];
                    list.Add(Build(s, Who(worked.Primary), Who(worked.Secondary)));
                }
                else
                for (var a = -1; a < _n; a++)
                    for (var b = -1; b < _n; b++)
                    {
                        if ((a >= 0 && (a == b || !free[s, a])) || (b >= 0 && !free[s, b])) continue;
                        var o = Build(s, a, b);
                        if ((a < 0 || o.HoursP <= _spare[a] + 1e-9) && (b < 0 || o.HoursS <= _spare[b] + 1e-9)) list.Add(o);
                    }
                _options[s] = [.. list.OrderBy(o => o.Local + Fairness(o))];
                _rest[s] = _rest[s + 1] + _options[s].Min(o => o.Local + Fairness(o));
            }
        }

        Option Build(int slot, int a, int b)
        {
            int w = slot / 2, band = slot % 2, gap = 0, holes = 0;
            double hp = 0, hs = 0;
            foreach (var app in _p.Apps)
            {
                if (app.ResponseMinutes <= 0) continue;
                var hours = (band == 0 ? app.DayCalls : app.NightCalls) * app.HoursPerCall;
                if (a >= 0 && Checker.CanFix(_p.Team[a], app.Name, w)) hp += hours;
                else if (b >= 0 && Checker.CanFix(_p.Team[b], app.Name, w))
                {
                    hs += hours;
                    if (app.ResponseMinutes <= 15) { gap += ResponseGap; holes++; }
                }
                else { gap += NobodyGap; holes++; }
            }
            gap += (a < 0 ? EmptyGap : 0) + (b < 0 ? EmptyGap : 0);
            double cost = 0, lp = 0, ls = 0;
            if (a >= 0) (cost, lp) = (cost + _p.Team[a].StandbyPerWeek + hp * _p.Team[a].HourlyRate, (Checker.WeekWeight + hp) * (_night[slot, a] ? Checker.NightWeight : 1));
            if (b >= 0) (cost, ls) = (cost + _p.Team[b].StandbyPerWeek + hs * _p.Team[b].HourlyRate, (Checker.WeekWeight + hs) * (_night[slot, b] ? Checker.NightWeight : 1));
            var old = w < _p.Rota.Count ? _p.Rota[w][band] : new Pair();
            double change = Moved(a, 0, old) + Moved(b, 1, old);
            var local = gap * Gap + _goal switch
            {
                Goal.LeastChange => change * 10_000 + cost * 0.001,
                Goal.Fairest => change + cost * 0.001,
                _ => cost * 10 + change,
            };
            return new(a, b, local, hp, hs, lp, ls, holes);
        }

        double Moved(int who, int role, Pair old)
        {
            if (who < 0) return 0;
            var name = _p.Team[who].Name;
            return old[role] == name ? 0 : old[1 - role] == name ? 0.1 : 1;
        }

        /// <summary>Growth in the sum of squared loads: the same hour costs more on someone who already carries more.</summary>
        double Fairness(in Option o)
        {
            if (!_fair) return 0;
            double f = 0;
            if (o.P >= 0) f += o.LoadP * (2 * _load[o.P] + o.LoadP);
            if (o.S >= 0) f += o.LoadS * (2 * _load[o.S] + o.LoadS);
            return f * 10;
        }

        bool Fits(int i, double hours, int slot)
        {
            if (i < 0 || slot < _p.LockedWeeks * 2) return true;
            if (_weeks[i] >= _p.Team[i].MaxWeeks || _hours[i] + hours > _spare[i] + 1e-9) return false;
            if (_night[slot, i] && _nights[i] >= _p.Team[i].MaxNightWeeks) return false;
            for (var s = Math.Max(0, slot / 2 * 2 - 2); s < slot; s++)
                if (_now[s].P == i || _now[s].S == i) return false;
            return true;
        }

        void Put(int i, double hours, double load, int slot, int sign)
        {
            if (i < 0) return;
            _weeks[i] += sign;
            _hours[i] += sign * hours;
            _load[i] += sign * load;
            if (_night[slot, i]) _nights[i] += sign;
        }

        /// <summary>True when an earlier path reached the same position at least as well, so this one cannot win.</summary>
        bool Dominated(int slot, double cost)
        {
            ulong key = (ulong)slot, last = 0;
            for (var i = 0; i < _n; i++) key = (key << 3) | (uint)_weeks[i];
            for (var i = 0; i < _n; i++) last = (last << 3) | (uint)_nights[i];
            ulong on = 0;
            for (var s = slot - 2; s < slot; s++)
            {
                if (_now[s].P >= 0) on |= 1ul << _now[s].P;
                if (_now[s].S >= 0) on |= 1ul << _now[s].S;
            }
            var k = (key, (last << 16) | on);
            if (!_seen.TryGetValue(k, out var list)) _seen[k] = list = [];
            foreach (var s in list) if (s.Beats(cost, _hours, _load, _fair)) return true;
            if (list.Count < 12) list.Add(new(cost, [.. _hours], [.. _load]));
            return false;
        }

        void Step(int slot, double cost)
        {
            if (cost + _rest[slot] >= _bestCost - 1e-7) return;
            if (slot == _now.Length)
            {
                _bestCost = cost;
                _now.CopyTo(_best, 0);
                return;
            }
            if (slot > 0 && slot % 2 == 0 && Dominated(slot, cost)) return;
            foreach (var o in _options[slot])
            {
                if (++_nodes > _cap) return;
                if (cost + o.Local + _rest[slot + 1] >= _bestCost - 1e-7) { if (_fair) continue; break; }
                if (!Fits(o.P, o.HoursP, slot) || !Fits(o.S, o.HoursS, slot)) continue;
                var step = o.Local + Fairness(o);
                Put(o.P, o.HoursP, o.LoadP, slot, 1);
                Put(o.S, o.HoursS, o.LoadS, slot, 1);
                _now[slot] = o;
                Step(slot + 1, cost + step);
                Put(o.P, o.HoursP, o.LoadP, slot, -1);
                Put(o.S, o.HoursS, o.LoadS, slot, -1);
            }
        }

        public Solution Run()
        {
            Step(0, 0);
            string? Name(int i) => i < 0 ? null : _p.Team[i].Name;
            Pair Of(Option o) => new(Name(o.P), Name(o.S));
            var rota = Enumerable.Range(0, _p.Weeks).Select(w => new RotaWeek(Of(_best[2 * w]), Of(_best[2 * w + 1]))).ToList();
            return new(rota, _best.Sum(o => o.Holes), _nodes <= _cap, _nodes);
        }

        public double Total(List<RotaWeek> rota)
        {
            double total = 0;
            for (var s = 0; s < rota.Count * 2; s++)
            {
                var pair = rota[s / 2][s % 2];
                var o = Build(s, _p.Team.FindIndex(e => e.Name == pair.Primary), _p.Team.FindIndex(e => e.Name == pair.Secondary));
                total += o.Local + Fairness(o);
                Put(o.P, 0, o.LoadP, s, 1);
                Put(o.S, 0, o.LoadS, s, 1);
            }
            for (var s = 0; s < rota.Count * 2; s++)
            {
                var pair = rota[s / 2][s % 2];
                var o = Build(s, _p.Team.FindIndex(e => e.Name == pair.Primary), _p.Team.FindIndex(e => e.Name == pair.Secondary));
                Put(o.P, 0, o.LoadP, s, -1);
                Put(o.S, 0, o.LoadS, s, -1);
            }
            return total;
        }
    }

    public static Solution Solve(Plan p, Goal goal, long nodeCap = DefaultCap) => new Search(p, goal, nodeCap).Run();

    /// <summary>What the solver minimises, for any rota. Tests compare it with an exhaustive search.</summary>
    public static Func<List<RotaWeek>, double> Scorer(Plan p, Goal goal) => new Search(p, goal, 0).Total;
}
