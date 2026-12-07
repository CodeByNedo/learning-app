"""Persistent personal checklist, independent of subjects and study-session tasks."""
from datetime import datetime, timezone
from flask import jsonify, request


def register_home_tasks(app, db):
    with db() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS home_tasks (
            id INTEGER PRIMARY KEY, body TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL, completed_at TEXT)""")

    @app.route('/api/home-tasks', methods=['GET', 'POST'])
    def home_tasks():
        with db() as connection:
            if request.method == 'GET':
                return jsonify(tasks=[dict(row) for row in connection.execute('SELECT * FROM home_tasks ORDER BY completed,id DESC')])
            data = request.get_json(silent=True)
            body = data.get('body') if isinstance(data, dict) else None
            if not isinstance(body, str) or not 1 <= len(body.strip()) <= 1000:
                return jsonify(error='Enter a task up to 1000 characters.'), 400
            cursor = connection.execute('INSERT INTO home_tasks(body,created_at) VALUES(?,?)',
                (body.strip(), datetime.now(timezone.utc).isoformat()))
            return jsonify(task=dict(connection.execute('SELECT * FROM home_tasks WHERE id=?', (cursor.lastrowid,)).fetchone()))

    @app.patch('/api/home-tasks/<int:task_id>')
    def home_task(task_id):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or type(data.get('completed')) is not bool:
            return jsonify(error='Choose whether the task is completed.'), 400
        with db() as connection:
            row = connection.execute('SELECT * FROM home_tasks WHERE id=?', (task_id,)).fetchone()
            if not row:
                return jsonify(error='Task not found.'), 404
            done = data['completed']
            connection.execute('UPDATE home_tasks SET completed=?,completed_at=? WHERE id=?',
                (int(done), datetime.now(timezone.utc).isoformat() if done else None, task_id))
            return jsonify(task=dict(connection.execute('SELECT * FROM home_tasks WHERE id=?', (task_id,)).fetchone()))
