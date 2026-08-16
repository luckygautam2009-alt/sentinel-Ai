from app.models.schemas import Task, TaskCreate, Priority, TaskStatus, RouteTarget


def test_task_create_defaults_to_normal_priority():
    tc = TaskCreate(prompt="hello world")
    assert tc.priority == Priority.NORMAL


def test_task_has_auto_generated_id_and_timestamp():
    t = Task(prompt="test task")
    assert t.id is not None
    assert len(t.id) > 0
    assert t.created_at is not None


def test_task_default_status_is_pending():
    t = Task(prompt="test task")
    assert t.status == TaskStatus.PENDING
    assert t.route == RouteTarget.UNRESOLVED


def test_empty_prompt_is_rejected():
    error_raised = False
    try:
        TaskCreate(prompt="")
    except Exception:
        error_raised = True
    assert error_raised is True