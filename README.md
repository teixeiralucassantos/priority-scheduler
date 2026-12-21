# priority-scheduler

A priority task scheduler with aging: a task's *effective* priority
rises the longer it waits, so a steady stream of newly-arriving
high-priority tasks can never make an old, low-priority task wait
forever. Without aging, that starvation is exactly what a plain
priority queue produces, and the demo shows both sides of the
contrast directly.

## Decisions worth knowing

- **A linear scan over pending tasks at pop time, deliberately not a
  heap.** A heap's ordering invariant assumes keys don't change out
  from under it; here every pending task's effective priority is a
  function of the current time, so all of them are implicitly
  changing on every tick. Keeping a heap correct under that would mean
  re-inserting every entry on every pop anyway, at which point the
  heap gives no real advantage over just scanning - so this project
  scans, honestly, rather than building and testing a heap variant
  that wouldn't actually be faster for this problem.
- **Ties are broken by submission order, two levels deep.** First by
  `submitted_at` (whoever arrived earlier goes first), then - for two
  tasks submitted at the exact same timestamp - by an internal
  monotonic sequence counter recording the true order `submit()` was
  actually called in. Without the second level, two tasks tied on both
  priority and timestamp would resolve in whatever order Python's
  `max()` happens to encounter them, which is an implementation detail,
  not a guarantee.
- **The starvation-prevention claim is demonstrated over a long
  simulated run, not just asserted as an algebraic fact about the
  aging formula.** The test suite and the demo both run the same
  pattern twice - once with aging off (confirming the low-priority
  task genuinely starves within the simulated window, so the "fix"
  isn't trivially always true) and once with aging on (confirming it
  eventually gets scheduled) - so the claim has a real contrast behind
  it, not just a one-sided check that could pass by accident.

## Usage

```python
from priority_scheduler import PriorityScheduler

scheduler = PriorityScheduler(aging_rate=0.3)
scheduler.submit("nightly-report", priority=1, submitted_at=0)
scheduler.submit("urgent-doc", priority=10, submitted_at=5)

scheduler.pop_next(current_time=5)  # "urgent-doc" - still much higher priority
# ... after enough waiting, "nightly-report"'s effective priority
# eventually exceeds any freshly-submitted high-priority task's.
```

## Tests

`pytest` (15 tests) plus an end-to-end demo: a print-job queue where a
background report eventually runs despite 29 higher-priority
interactive jobs arriving first, the same scenario with aging turned
off to show genuine starvation instead, and a submission-order
tie-break check.

- `test_no_aging_means_a_low_priority_task_can_starve_indefinitely`
  and `test_aging_eventually_lets_a_low_priority_task_overtake` are
  the paired regression coverage for the core starvation-prevention
  claim - one confirming the failure mode exists without aging, the
  other confirming aging actually fixes it.
- `test_equal_priority_and_equal_submission_time_breaks_by_submission_order`
  is the direct regression coverage for the two-level tie-break.

## Known limitations

- O(n) per `pop_next`/`peek_next` call, by design (see above) - not
  suitable for a workload with an enormous number of simultaneously
  pending tasks where per-operation cost matters more than the
  simplicity and provable correctness this trades for it.
- A single global linear aging rate, not configurable per task or per
  priority tier.
- No preemption: this schedules which task runs *next*, but has no
  notion of interrupting a task that's already running.
