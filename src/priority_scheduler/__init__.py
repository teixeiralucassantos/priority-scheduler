"""A priority task scheduler with aging to guarantee no task starves forever."""

from .scheduler import PriorityScheduler, SchedulerError, Task

__version__ = "0.1.0"

__all__ = ["PriorityScheduler", "SchedulerError", "Task"]
