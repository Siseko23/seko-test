from app import create_app
from app.models import db, OperationsTask


def _login(client):
    return client.post('/auth/login', data={
        'email': 'supplier1@movement.com',
        'password': 'supplier123',
    }, follow_redirects=False)


def test_operations_inbox_renders_filters_and_closes_task():
    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with app.app_context():
        task = OperationsTask(
            department='operations',
            title='Phase 6 test booking action',
            priority='High',
        )
        db.session.add(task)
        db.session.commit()
        task_id = task.id

    try:
        client = app.test_client()
        assert _login(client).status_code == 302

        response = client.get('/tms/operations/inbox')
        assert response.status_code == 200
        assert b'Operations Inbox' in response.data
        assert b'Phase 6 test booking action' in response.data

        response = client.get('/tms/operations/inbox?category=Operations&priority=High')
        assert response.status_code == 200
        assert b'Phase 6 test booking action' in response.data

        response = client.post(f'/tms/operations/inbox/task/{task_id}/close', follow_redirects=False)
        assert response.status_code == 302
        with app.app_context():
            assert db.session.get(OperationsTask, task_id).status == 'Closed'
    finally:
        with app.app_context():
            task = db.session.get(OperationsTask, task_id)
            if task:
                db.session.delete(task)
                db.session.commit()


def test_legacy_operations_inbox_redirect():
    app = create_app('development')
    app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    client = app.test_client()
    _login(client)
    response = client.get('/supplier/operations-inbox', follow_redirects=False)
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/tms/operations/inbox')
