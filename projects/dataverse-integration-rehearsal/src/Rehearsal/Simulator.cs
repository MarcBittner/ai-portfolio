namespace Rehearsal;

/// <summary>Plays every row change of a job through a design, event by event, on a virtual clock.
/// Nothing is random, so a run can be repeated to trace one record.</summary>
public static class Simulator
{
    const double Horizon = 72 * 3600;
    const int MaxEvents = 6_000_000;
    const int MaxReplays = 12;
    const int FixedTries = 4;
    const double FixedWait = 5;

    public static Outcome Run(Job j, Design d, Assumptions a, bool stopAtFirstFailure = false,
        int? watchKey = null, List<TraceLine>? trace = null, CancellationToken cancel = default) =>
        new Session(j, d, a, stopAtFirstFailure, watchKey, trace).Play(cancel);

    enum Kind { Step, Done, Wake }

    sealed class Lane
    {
        public List<int> Feed = [];
        public int Next;
        public PriorityQueue<int, (double, int)> Replay = new();
        public Stack<Worker> Idle = new();
        public double WakeAt = double.PositiveInfinity;
    }

    sealed class Worker(int id, Lane lane, User user)
    {
        public readonly int Id = id;
        public readonly Lane Lane = lane;
        public readonly User User = user;
        public readonly Stack<int[]> Split = new();
        public int[]? Items;
        public bool LookingUp, Exists, TimedOut;
        public int Tries;
        public double SentAt, ExecSeconds;
    }

    /// <summary>One application user's five minute window, kept in one second buckets.</summary>
    sealed class User(Assumptions a)
    {
        const int Size = (int)Limits.WindowSeconds;
        readonly double[] exec = new double[Size];
        readonly int[] count = new int[Size];
        long second;
        double execSum;
        int countSum;
        public int InFlight;

        void MoveTo(double t)
        {
            var now = (long)t;
            for (var steps = 0; second < now && steps < Size; steps++) Clear(++second);
            second = Math.Max(second, now);
        }

        void Clear(long s)
        {
            var i = (int)(s % Size);
            execSum -= exec[i];
            countSum -= count[i];
            exec[i] = 0;
            count[i] = 0;
        }

        /// <summary>Null when the call is let in, else the limit it hit and how long to wait.</summary>
        public (string Limit, double RetryAfter)? Admit(double t, double seconds)
        {
            MoveTo(t);
            if (InFlight >= a.ConcurrentRequests) return ("calls at once", 1);
            var limit = countSum >= a.RequestsPerWindow ? "requests" : execSum >= a.ExecSecondsPerWindow ? "execution time" : null;
            // A refused call counts too: hammering on makes the wait longer.
            count[second % Size]++;
            countSum++;
            if (limit is null)
            {
                // Charged at the start: the platform does not say when it counts a running call, and this is the cautious reading.
                InFlight++;
                exec[second % Size] += seconds;
                execSum += seconds;
                return null;
            }
            double e = execSum, c = countSum;
            for (var age = Size - 1; age >= 0; age--)
            {
                var s = second - age;
                if (s < 0) continue;
                e -= exec[s % Size];
                c -= count[s % Size];
                if (e <= a.ExecSecondsPerWindow * 0.9 && c <= a.RequestsPerWindow * 0.9) return (limit, s + Size + 1 - t);
            }
            return (limit, Size);
        }

        public void Finish() => InFlight--;
    }

    /// <summary>The job as a list of row changes. Every rehearsal of one job reads the same feed.</summary>
    sealed class Feed
    {
        public readonly Job Job;
        public readonly int Keys;
        public readonly int[] KeyOf;
        public readonly byte[] VersionOf, Latest;
        public readonly double[] Arrives, ParentAt;
        static volatile Feed? last;

        public static Feed Of(Job j)
        {
            var known = last;
            return known is not null && Shape(known.Job) == Shape(j) ? known : last = new Feed(j);
        }

        static (int, int, double, int, double) Shape(Job j) => (j.Changes, j.ChangedTwice, j.ArriveOverMinutes, j.EarlyRows, j.ParentDelayMinutes);

        Feed(Job j)
        {
            Job = j;
            var n = j.Changes;
            var twice = Math.Clamp(j.ChangedTwice, 0, n / 2);
            Keys = n - twice;
            KeyOf = new int[n];
            VersionOf = new byte[n];
            Arrives = new double[n];
            ParentAt = new double[Keys];
            Latest = new byte[Keys];
            Array.Fill(Latest, (byte)1);

            var place = new double[n];
            for (var k = 0; k < Keys; k++) (KeyOf[k], VersionOf[k], place[k]) = (k, 1, k);
            for (var r = 0; r < twice; r++)
            {
                var k = (int)((long)r * Keys / twice);
                Latest[k] = 2;
                (KeyOf[Keys + r], VersionOf[Keys + r], place[Keys + r]) = (k, 2, k + 1.5 + Spread(k) % 40);
            }
            Array.Sort(place.ToArray(), KeyOf);
            Array.Sort(place, VersionOf);

            var spacing = j.ArriveOverMinutes * 60 / n;
            for (var i = 0; i < n; i++) Arrives[i] = i * spacing;
            var early = Math.Clamp(j.EarlyRows, 0, Keys);
            for (var i = 0; i < early; i++)
            {
                var k = (int)(((long)i * 2 + 1) * Keys / (2L * early));
                ParentAt[k] = k * (double)n / Keys * spacing + j.ParentDelayMinutes * 60;
            }
        }
    }

    static int Spread(int k) => (int)((uint)k * 2654435761u >> 7);

    sealed class Session
    {
        readonly Job job;
        readonly Design design;
        readonly Assumptions a;
        readonly bool stop;
        readonly int? watch;
        readonly List<TraceLine>? trace;
        readonly PriorityQueue<(Kind Kind, Worker? Worker, Lane? Lane), (double, long)> events = new();
        long order;

        readonly int keys;
        readonly int[] keyOf;
        readonly byte[] versionOf;
        readonly double[] arrives;
        readonly double[] parentAt;
        readonly byte[] replays;
        readonly byte[] latest, written, current, records;
        readonly bool[] late;
        readonly int[] seen;
        int stamp;
        readonly Dictionary<int, string> whyKey = [];
        readonly List<int> landedPerMinute = [];

        readonly Lane[] lanes;
        readonly Worker[] workers;
        int requests, throttled, writes, rowsWritten;
        double lastCommit, worstDelay;
        long flowDay;
        int flowUsed;
        bool failed;

        public Session(Job j, Design d, Assumptions assumptions, bool stopAtFirstFailure, int? watchKey, List<TraceLine>? lines)
        {
            (job, design, a, stop, watch, trace) = (j, d, assumptions, stopAtFirstFailure, watchKey, lines);
            var feed = Feed.Of(j);
            var n = j.Changes;
            (keys, keyOf, versionOf, arrives, parentAt, latest) = (feed.Keys, feed.KeyOf, feed.VersionOf, feed.Arrives, feed.ParentAt, feed.Latest);
            replays = new byte[n];
            written = new byte[keys];
            current = new byte[keys];
            records = new byte[keys];
            late = new bool[keys];
            seen = new int[keys];

            lanes = Enumerable.Range(0, d.Lanes ? d.Parallel : 1).Select(_ => new Lane()).ToArray();
            for (var i = 0; i < n; i++) lanes[lanes.Length == 1 ? 0 : Spread(keyOf[i]) % lanes.Length].Feed.Add(i);
            var users = Enumerable.Range(0, d.AppUsers).Select(_ => new User(a)).ToArray();
            workers = Enumerable.Range(0, d.Parallel).Select(i => new Worker(i + 1, lanes[i % lanes.Length], users[i % users.Length])).ToArray();
        }

        void At(double t, Kind kind, Worker? w, Lane? lane = null) => events.Enqueue((kind, w, lane), (t, order++));

        public Outcome Play(CancellationToken cancel)
        {
            foreach (var w in workers) At(0, Kind.Step, w);
            var played = 0;
            var finished = true;
            while (events.TryDequeue(out var e, out var when))
            {
                var t = when.Item1;
                if (failed || t > Horizon) { finished = false; break; }
                if (++played > MaxEvents) throw new OperationCanceledException("Too many calls to play.");
                if ((played & 4095) == 0) cancel.ThrowIfCancellationRequested();
                if (e.Kind == Kind.Step) Step(e.Worker!, t);
                else if (e.Kind == Kind.Done) Done(e.Worker!, t);
                else if (e.Lane!.WakeAt == t)
                {
                    e.Lane.WakeAt = double.PositiveInfinity;
                    if (e.Lane.Idle.TryPop(out var w)) Step(w, t);
                }
            }
            return Sum(finished);
        }

        void SetWake(Lane lane, double t)
        {
            if (lane.Idle.Count == 0) return;
            var next = lane.Next < lane.Feed.Count ? arrives[lane.Feed[lane.Next]] : double.PositiveInfinity;
            if (lane.Replay.TryPeek(out _, out var ready)) next = Math.Min(next, ready.Item1);
            next = Math.Max(next, t);
            if (next >= lane.WakeAt) return;
            lane.WakeAt = next;
            At(next, Kind.Wake, null, lane);
        }

        int[]? Take(Worker w, double t)
        {
            if (w.Split.TryPop(out var half)) return half;
            var lane = w.Lane;
            var size = design.RowsPerRequest;
            var items = new List<int>(Math.Min(size, 100));
            stamp++;
            while (items.Count < size)
            {
                int m;
                if (lane.Replay.TryPeek(out _, out var ready) && ready.Item1 <= t) m = lane.Replay.Dequeue();
                else if (lane.Next < lane.Feed.Count && arrives[lane.Feed[lane.Next]] <= t) m = lane.Feed[lane.Next++];
                else break;
                var k = keyOf[m];
                if (design.Lanes)
                {
                    if (versionOf[m] < written[k]) { Log(m, t, w, "Skip", "dropped", "a newer change is already in Dataverse"); continue; }
                    if (seen[k] == stamp)
                    {
                        var at = items.FindIndex(x => keyOf[x] == k);
                        if (versionOf[m] > versionOf[items[at]]) items[at] = m;
                        Log(m, t, w, "Merge", "one row", "both changes were in the same batch, the newer one is sent");
                        continue;
                    }
                    seen[k] = stamp;
                }
                items.Add(m);
            }
            return items.Count == 0 ? null : items.ToArray();
        }

        void Step(Worker w, double t)
        {
            if (w.Items is null)
            {
                w.Items = Take(w, t);
                if (w.Items is null)
                {
                    w.Lane.Idle.Push(w);
                    SetWake(w.Lane, t);
                    return;
                }
                SetWake(w.Lane, t);
                w.Tries = 0;
                w.LookingUp = design.Write == Write.LookupThenWrite;
            }
            var items = w.Items;
            if (design.Route == Route.Flow)
            {
                var day = (long)(t / 86400);
                if (day > flowDay) (flowDay, flowUsed) = (day, 0);
                var cost = w.Tries == 0 && w.LookingUp == (design.Write == Write.LookupThenWrite) ? a.FlowActionsPerRow : 1;
                if (flowUsed + cost > a.FlowRequestsPerDay)
                {
                    Log(items, t, w, "Flow run waits", "held", "the daily Power Platform request allowance is spent");
                    At((day + 1) * 86400, Kind.Step, w);
                    return;
                }
                flowUsed += cost;
            }
            w.SentAt = t;
            var outageStart = job.OutageAtMinute * 60;
            if (t >= outageStart && t < outageStart + job.OutageMinutes * 60)
            {
                Refused(w, t + a.NetworkMs / 1000, "503", "Dataverse is not reachable", Math.Min(60, Math.Pow(2, Math.Min(w.Tries + 1, 6))));
                return;
            }
            var ms = w.LookingUp ? a.RequestMs + a.LookupMs
                : SameKeyTwice(items) ? a.RequestMs
                : Limits.ServerMs(design, job, a, items.Length);
            w.TimedOut = ms > a.SaveTimeoutSeconds * 1000;
            w.ExecSeconds = Math.Min(ms / 1000, a.SaveTimeoutSeconds);
            if (w.User.Admit(t, w.ExecSeconds) is { } wait)
            {
                throttled++;
                Refused(w, t + a.NetworkMs / 1000, "429", $"over the {wait.Limit} limit, Retry-After {Math.Ceiling(wait.RetryAfter):0} s", wait.RetryAfter);
                return;
            }
            requests++;
            At(t + a.NetworkMs / 1000 + w.ExecSeconds, Kind.Done, w);
        }

        bool SameKeyTwice(int[] items)
        {
            if (items.Length == 1 || design.Lanes) return false;
            stamp++;
            foreach (var m in items)
            {
                if (seen[keyOf[m]] == stamp) return true;
                seen[keyOf[m]] = stamp;
            }
            return false;
        }

        void Refused(Worker w, double t, string code, string why, double backoff)
        {
            w.Tries++;
            Log(w.Items!, w.SentAt, w, Call(w), code, why);
            if (design.Throttle == Throttle.HonourRetryAfter) At(t + backoff, Kind.Step, w);
            else if (w.Tries < FixedTries) At(t + FixedWait, Kind.Step, w);
            else GiveUp(w, t, code == "429" ? "the worker gave up after 4 tries on 429" : "the worker gave up after 4 tries during the outage");
        }

        void Done(Worker w, double t)
        {
            w.User.Finish();
            var items = w.Items!;
            if (w.LookingUp)
            {
                w.Exists = records[keyOf[items[0]]] > 0;
                Log(items, w.SentAt, w, Call(w), "200", w.Exists ? "found" : "not found, so create it");
                w.LookingUp = false;
                w.Tries = 0;
                Step(w, t);
                return;
            }
            if (w.TimedOut) { Rejected(w, t, "the save ran past the two minute limit and rolled back"); return; }
            if (SameKeyTwice(items)) { Rejected(w, t, "two changes to one record in one UpsertMultiple call"); return; }
            foreach (var m in items)
                if (parentAt[keyOf[m]] > t) { Rejected(w, t, "a row arrived before its parent record"); return; }

            foreach (var m in items) Commit(w, m, t);
            var lost = job.LostReplyEvery > 0 && ++writes % job.LostReplyEvery == job.LostReplyEvery / 2;
            if (lost)
            {
                Log(items, w.SentAt, w, Call(w), "no reply", Effect(w) + " in Dataverse, but the answer never came back");
                w.Tries++;
                var after = Math.Max(t, w.SentAt + a.ReplyTimeoutSeconds);
                if (design.Throttle == Throttle.FixedRetries && w.Tries >= FixedTries) GiveUp(w, after, "the worker gave up after 4 tries without a reply");
                else At(after, Kind.Step, w);
                return;
            }
            Log(items, w.SentAt, w, Call(w), w.Exists || design.Write != Write.LookupThenWrite ? "200" : "201", Effect(w));
            Free(w, t);
        }

        string Effect(Worker w) => design.Write == Write.LookupThenWrite ? w.Exists ? "updated" : "a record was created" : "written by alternate key";

        void Free(Worker w, double t)
        {
            w.Items = null;
            At(t + (design.Route == Route.Flow ? a.FlowOverheadMs / 1000 : 0), Kind.Step, w);
        }

        void Commit(Worker w, int m, double t)
        {
            var k = keyOf[m];
            var v = versionOf[m];
            rowsWritten++;
            lastCommit = t;
            var create = design.Write == Write.LookupThenWrite && !w.Exists;
            if (create && records[k] > 0) records[k] = (byte)Math.Min(255, records[k] + 1);
            else
            {
                records[k] = Math.Max(records[k], (byte)1);
                current[k] = v;
            }
            if (v == latest[k] && written[k] < v)
            {
                var delay = t - arrives[m];
                worstDelay = Math.Max(worstDelay, delay);
                late[k] = delay > job.DeadlineMinutes * 60;
                var minute = (int)(t / 60);
                while (landedPerMinute.Count <= minute) landedPerMinute.Add(0);
                landedPerMinute[minute]++;
            }
            written[k] = Math.Max(written[k], v);
            if (stop && (late[k] || records[k] > 1 || current[k] < written[k])) failed = true;
        }

        /// <summary>UpsertMultiple on a standard table is one transaction: one bad row rolls back all of them.</summary>
        void Rejected(Worker w, double t, string why)
        {
            var items = w.Items!;
            Log(items, w.SentAt, w, Call(w), "400", why + (items.Length > 1 ? $", all {items.Length} rows rolled back" : ""));
            if (items.Length == 1 || design.FailedRows == FailedRows.Park) { GiveUp(w, t, why); return; }
            var middle = items.Length / 2;
            w.Split.Push(items[middle..]);
            w.Split.Push(items[..middle]);
            Log(items, t, w, "Split", $"{middle} + {items.Length - middle}", "the batch is cut in half to find the bad row");
            Free(w, t);
        }

        void GiveUp(Worker w, double t, string why)
        {
            var lane = w.Lane;
            foreach (var m in w.Items!)
            {
                if (design.FailedRows == FailedRows.SplitAndReplay && replays[m] < MaxReplays)
                {
                    replays[m]++;
                    var every = a.ReplayEveryMinutes * 60;
                    var ready = (Math.Floor(t / every) + 1) * every;
                    lane.Replay.Enqueue(m, (ready, m));
                    Log(m, t, w, "Park", "replay later", why);
                    continue;
                }
                whyKey[keyOf[m]] = why;
                Log(m, t, w, "Dead-letter", "stays there", why);
                if (stop && versionOf[m] == latest[keyOf[m]]) failed = true;
            }
            SetWake(lane, t);
            Free(w, t);
        }

        string Call(Worker w)
        {
            var set = SetName(job.Table);
            if (w.LookingUp) return $"GET {set}?$filter=erp_sourceid eq '{Label(keyOf[w.Items![0]])}'";
            return design.Write switch
            {
                Write.LookupThenWrite => w.Exists ? $"PATCH {set}(<id>)" : $"POST {set}",
                Write.Upsert => $"PATCH {set}(erp_sourceid='{Label(keyOf[w.Items![0]])}')",
                _ => $"POST {set}/Microsoft.Dynamics.CRM.UpsertMultiple, {w.Items!.Length} rows",
            };
        }

        void Log(int[] items, double t, Worker w, string text, string result, string note)
        {
            if (trace is null) return;
            foreach (var m in items) Log(m, t, w, text, result, note);
        }

        void Log(int m, double t, Worker w, string text, string result, string note)
        {
            if (trace is null || keyOf[m] != watch || trace.Count >= 200) return;
            var which = latest[keyOf[m]] == 2 ? versionOf[m] == 1 ? " (older change)" : " (newer change)" : "";
            trace.Add(new(t / 60, $"{(design.Route == Route.Flow ? "Flow run" : "Worker")} {w.Id}", text + which, result, note));
        }

        Outcome Sum(bool finished)
        {
            int missing = 0, duplicates = 0, stale = 0, tooLate = 0, count = 0;
            var reasons = new Dictionary<string, int>();
            int? missingKey = null, duplicateKey = null, staleKey = null, lateKey = null;
            for (var k = 0; k < keys; k++)
            {
                count += records[k];
                if (written[k] < latest[k])
                {
                    missing++;
                    if (whyKey.TryGetValue(k, out var why)) reasons[why] = reasons.GetValueOrDefault(why) + 1;
                    missingKey ??= k;
                }
                if (records[k] > 1) { duplicates += records[k] - 1; duplicateKey ??= k; }
                else if (written[k] == latest[k] && current[k] < written[k]) { stale++; staleKey ??= k; }
                if (late[k]) { tooLate++; lateKey ??= k; }
            }
            var step = Math.Max(1, (int)Math.Ceiling(landedPerMinute.Count / 160.0));
            var series = new List<int> { 0 };
            var sum = 0;
            for (var i = 0; i < landedPerMinute.Count; i++)
            {
                sum += landedPerMinute[i];
                if ((i + 1) % step == 0 || i == landedPerMinute.Count - 1) series.Add(sum);
            }
            return new Outcome
            {
                Finished = finished, FinishedMinute = lastCommit / 60, WorstDelayMinutes = worstDelay / 60,
                Records = count, Missing = missing, Duplicates = duplicates, Stale = stale, Late = tooLate,
                Throttled = throttled, Requests = requests, LogicStillToRun = design.Logic == Logic.AfterLoad && job.LogicMsPerRow > 0 ? rowsWritten : 0,
                MissingWhy = reasons.Count == 0 ? null : string.Join("; ", reasons.OrderByDescending(x => x.Value).Select(x => $"{x.Key} ({x.Value:N0})"))
                    + (missing > reasons.Values.Sum() ? $"; still waiting after 72 hours ({missing - reasons.Values.Sum():N0})" : ""),
                MissingKey = missingKey, DuplicateKey = duplicateKey, StaleKey = staleKey, LateKey = lateKey,
                Series = [.. series], SeriesStepMinutes = step,
            };
        }
    }

    /// <summary>The entity set name Dataverse gives a table by default.</summary>
    public static string SetName(string table) =>
        table.EndsWith('y') && table.Length > 1 && !"aeiou".Contains(table[^2]) ? table[..^1] + "ies"
        : table.EndsWith('s') || table.EndsWith('x') || table.EndsWith("ch") || table.EndsWith("sh") ? table + "es" : table + "s";

    public static string Label(int key) => $"{key + 1:000000}";
}
