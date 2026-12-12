"""CPU scheduling algorithms. Each module is independent and returns a ScheduleResult."""
from algorithms.fcfs import schedule_fcfs
from algorithms.mlfq import schedule_mlfq
from algorithms.priority import schedule_priority_non_preemptive, schedule_priority_preemptive
from algorithms.round_robin import schedule_round_robin
from algorithms.sjf import schedule_sjf
from algorithms.srtf import schedule_srtf

__all__ = [
    "schedule_fcfs",
    "schedule_sjf",
    "schedule_srtf",
    "schedule_round_robin",
    "schedule_priority_non_preemptive",
    "schedule_priority_preemptive",
    "schedule_mlfq",
]
