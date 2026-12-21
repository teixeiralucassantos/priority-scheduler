import pytest

from priority_scheduler.scheduler import PriorityScheduler, SchedulerError


class TestBasics:
    def test_empty_scheduler(self):
        scheduler = PriorityScheduler()
        assert scheduler.is_empty()
        assert scheduler.pop_next(0) is None

    def test_submit_and_pop_single_task(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=5, submitted_at=0)
        task = scheduler.pop_next(0)
        assert task.task_id == "a"
        assert scheduler.is_empty()

    def test_negative_aging_rate_refused(self):
        with pytest.raises(SchedulerError):
            PriorityScheduler(aging_rate=-1)

    def test_pop_removes_the_task_from_pending(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=1, submitted_at=0)
        scheduler.submit("b", priority=1, submitted_at=0)
        scheduler.pop_next(0)
        assert len(scheduler) == 1

    def test_peek_does_not_remove(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=1, submitted_at=0)
        scheduler.peek_next(0)
        assert len(scheduler) == 1


class TestPriorityOrdering:
    def test_higher_priority_task_is_picked_first(self):
        scheduler = PriorityScheduler()
        scheduler.submit("low", priority=1, submitted_at=0)
        scheduler.submit("high", priority=10, submitted_at=0)
        assert scheduler.pop_next(0).task_id == "high"

    def test_tasks_popped_in_descending_priority_order(self):
        scheduler = PriorityScheduler()
        scheduler.submit("mid", priority=5, submitted_at=0)
        scheduler.submit("low", priority=1, submitted_at=0)
        scheduler.submit("high", priority=10, submitted_at=0)
        order = [scheduler.pop_next(0).task_id for _ in range(3)]
        assert order == ["high", "mid", "low"]


class TestTieBreaking:
    def test_equal_priority_breaks_by_earlier_submission_first(self):
        """FIFO fairness among exactly tied priorities - the task
        that arrived first is scheduled first, never an arbitrary or
        insertion-order-dependent choice."""
        scheduler = PriorityScheduler()
        scheduler.submit("second", priority=5, submitted_at=2)
        scheduler.submit("first", priority=5, submitted_at=1)
        assert scheduler.pop_next(10).task_id == "first"

    def test_equal_priority_and_equal_submission_time_breaks_by_submission_order(self):
        """Two tasks submitted at the exact same timestamp still need
        a deterministic tie-break - whichever was actually submit()'d
        first (tracked by the internal sequence counter) wins, rather
        than the result depending on Python's unspecified behavior for
        equal sort keys."""
        scheduler = PriorityScheduler()
        scheduler.submit("submitted_first", priority=5, submitted_at=0)
        scheduler.submit("submitted_second", priority=5, submitted_at=0)
        assert scheduler.pop_next(0).task_id == "submitted_first"


class TestAgingPreventsStarvation:
    def test_no_aging_means_a_low_priority_task_can_starve_indefinitely(self):
        """With aging_rate=0 (the default), nothing changes over
        time - a baseline confirming the contrast with aging turned on
        below, so the starvation-prevention test isn't accidentally
        passing because pop_next always just returns the only pending
        task regardless of aging."""
        scheduler = PriorityScheduler(aging_rate=0.0)
        scheduler.submit("low", priority=1, submitted_at=0)
        for t in range(1, 50):
            scheduler.submit(f"high{t}", priority=10, submitted_at=t)
            picked = scheduler.pop_next(t)
            assert picked.task_id != "low"  # never once gets picked

    def test_aging_eventually_lets_a_low_priority_task_overtake(self):
        """The core guarantee this project exists to provide: given
        enough waiting time, a low-priority task's effective priority
        must eventually exceed that of every freshly-submitted
        high-priority task, which only ever gets a *little* older
        before being scheduled away - demonstrated over a long
        simulated run rather than asserted as a formula."""
        scheduler = PriorityScheduler(aging_rate=0.5)
        scheduler.submit("low", priority=1, submitted_at=0)
        scheduled_low = False
        for t in range(1, 100):
            scheduler.submit(f"high{t}", priority=10, submitted_at=t)
            picked = scheduler.pop_next(t)
            if picked.task_id == "low":
                scheduled_low = True
                break
        assert scheduled_low, "the low-priority task should have aged past the threshold"

    def test_effective_priority_increases_monotonically_with_wait_time(self):
        scheduler = PriorityScheduler(aging_rate=0.2)
        scheduler.submit("a", priority=3, submitted_at=0)
        task = scheduler.pending_tasks()[0]
        earlier = scheduler.effective_priority(task, current_time=5)
        later = scheduler.effective_priority(task, current_time=10)
        assert later > earlier

    def test_current_time_before_submission_raises(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=1, submitted_at=10)
        with pytest.raises(SchedulerError):
            scheduler.peek_next(5)


class TestPendingTasks:
    def test_pending_tasks_reflects_current_state(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=1, submitted_at=0)
        scheduler.submit("b", priority=2, submitted_at=0)
        assert {t.task_id for t in scheduler.pending_tasks()} == {"a", "b"}
        scheduler.pop_next(0)
        assert len(scheduler.pending_tasks()) == 1

    def test_pending_tasks_returns_a_copy(self):
        scheduler = PriorityScheduler()
        scheduler.submit("a", priority=1, submitted_at=0)
        snapshot = scheduler.pending_tasks()
        snapshot.clear()
        assert len(scheduler) == 1
