import os
import pytest

from app.queue.task_queue import TaskQueue
from app.models.schemas import Task, Priority, TaskStatus


TEST_DB = "test_sentinel.db"


@pytest.fixture
def queue():
    """
    Creates a FRESH TaskQueue backed by a throwaway test database
    for each test, and deletes the file afterward. This way tests
    never interfere with each other or with your real sentinel.db.
    """
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    q = TaskQueue(db_path=TEST_DB)
    yield q
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)


def test_enqueue_and_get_task(queue):
    task = Task(prompt="hello", priority=Priority.NORMAL)
    queue.enqueue(task)

    fetched = queue.get_task(task.id)
    assert fetched is not None
    assert fetched.prompt == "hello"
    assert fetched.status == TaskStatus.PENDING


def test_dequeue_respects_priority_order(queue):
    """critical > high > normal > low, regardless of insertion order."""
    low = Task(prompt="low task", priority=Priority.LOW)
    critical = Task(prompt="critical task", priority=Priority.CRITICAL)
    normal = Task(prompt="normal task", priority=Priority.NORMAL)

    queue.enqueue(low)
    queue.enqueue(normal)
    queue.enqueue(critical)

    first = queue.dequeue_next()
    assert first.id == critical.id

    second = queue.dequeue_next()
    assert second.id == normal.id

    third = queue.dequeue_next()
    assert third.id == low.id


def test_dequeue_is_fifo_within_same_priority(queue):
    first_in = Task(prompt="first", priority=Priority.NORMAL)
    queue.enqueue(first_in)

    second_in = Task(prompt="second", priority=Priority.NORMAL)
    queue.enqueue(second_in)

    result = queue.dequeue_next()
    assert result.id == first_in.id


def test_dequeue_marks_task_as_processing(queue):
    task = Task(prompt="test", priority=Priority.NORMAL)
    queue.enqueue(task)

    dequeued = queue.dequeue_next()
    assert dequeued.status == TaskStatus.PROCESSING

    fetched = queue.get_task(task.id)
    assert fetched.status == TaskStatus.PROCESSING


def test_dequeue_empty_queue_returns_none(queue):
    result = queue.dequeue_next()
    assert result is None


def test_update_status_to_completed_sets_result_and_timestamp(queue):
    task = Task(prompt="test", priority=Priority.NORMAL)
    queue.enqueue(task)

    queue.update_status(task.id, TaskStatus.COMPLETED, result="the answer")

    fetched = queue.get_task(task.id)
    assert fetched.status == TaskStatus.COMPLETED
    assert fetched.result == "the answer"
    assert fetched.completed_at is not None


def test_queue_depth_counts_only_unresolved_tasks(queue):
    queue.enqueue(Task(prompt="pending 1", priority=Priority.NORMAL))
    queue.enqueue(Task(prompt="pending 2", priority=Priority.NORMAL))
    done_task = Task(prompt="done", priority=Priority.NORMAL)
    queue.enqueue(done_task)
    queue.update_status(done_task.id, TaskStatus.COMPLETED, result="ok")

    assert queue.queue_depth() == 2


def test_persistence_across_reconnect(queue):
    """
    Simulates 'kill server, restart, queue still there' by opening
    a SECOND TaskQueue instance pointed at the same file.
    """
    task = Task(prompt="survive restart", priority=Priority.HIGH)
    queue.enqueue(task)

    reloaded_queue = TaskQueue(db_path=TEST_DB)
    fetched = reloaded_queue.get_task(task.id)

    assert fetched is not None
    assert fetched.prompt == "survive restart"


def test_completed_status_clears_previous_error(queue):
    """When a task previously failed with an error and later completes, the error field is cleared."""
    task = Task(prompt="retry test", priority=Priority.HIGH)
    queue.enqueue(task)

    # 1. Mark failed with an error
    queue.update_status(task.id, TaskStatus.FAILED, error="Ollama offline")
    failed_task = queue.get_task(task.id)
    assert failed_task.status == TaskStatus.FAILED
    assert failed_task.error == "Ollama offline"

    # 2. Mark completed on successful retry
    queue.update_status(task.id, TaskStatus.COMPLETED, result="Success after retry")
    completed_task = queue.get_task(task.id)
    assert completed_task.status == TaskStatus.COMPLETED
    assert completed_task.result == "Success after retry"
    assert completed_task.error is None