"""A priority scheduler with aging: a task's *effective* priority
rises the longer it waits, so a steady stream of newly-arriving
high-priority tasks can never make an old, low-priority task wait
forever - the classic starvation failure mode of a plain priority
queue with no aging at all.

Deliberately a linear scan over pending tasks at pop time, not a
heap. A heap's ordering invariant assumes keys don't change out from
under it; here every task's effective priority is a function of the
current time, so *every* pending task's key is implicitly changing on
every tick, which a plain heap can't reflect without re-inserting
every entry on every pop anyway - at which point the heap gives no
real advantage over just scanning. See the README for the
performance trade-off this implies.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field
from typing import Any

__all__ = ["SchedulerError", "PriorityScheduler", "Task"]


class SchedulerError(ValueError):
    pass


@dataclass(frozen=True)
class Task:
    task_id: Any
    base_priority: float
    submitted_at: float
    sequence: int = field(compare=False)


class PriorityScheduler:
    def __init__(self, aging_rate: float = 0.0) -> None:
        if aging_rate < 0:
            raise SchedulerError("aging_rate must be non-negative")
        self._aging_rate = aging_rate
        self._pending: list[Task] = []
        self._sequence_counter = itertools.count()

    def __len__(self) -> int:
        return len(self._pending)

    def is_empty(self) -> bool:
        return not self._pending

    def submit(self, task_id: Any, priority: float, submitted_at: float) -> Task:
        task = Task(
            task_id=task_id,
            base_priority=priority,
            submitted_at=submitted_at,
            sequence=next(self._sequence_counter),
        )
        self._pending.append(task)
        return task

    def effective_priority(self, task: Task, current_time: float) -> float:
        if current_time < task.submitted_at:
            raise SchedulerError(
                f"current_time {current_time} is before task {task.task_id}'s "
                f"submission time {task.submitted_at}"
            )
        waited = current_time - task.submitted_at
        return task.base_priority + self._aging_rate * waited

    def peek_next(self, current_time: float) -> Task | None:
        if not self._pending:
            return None
        return max(
            self._pending,
            key=lambda task: (
                self.effective_priority(task, current_time),
                # Among exactly tied effective priorities, the task
                # that arrived earlier wins - plain FIFO fairness as
                # the tie-break, never an arbitrary/undefined order.
                -task.submitted_at,
                -task.sequence,
            ),
        )

    def pop_next(self, current_time: float) -> Task | None:
        task = self.peek_next(current_time)
        if task is not None:
            self._pending.remove(task)
        return task

    def pending_tasks(self) -> list[Task]:
        return list(self._pending)
