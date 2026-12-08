"""Persistent personal checklist, independent of subjects and study-session tasks."""
from datetime import datetime, timezone
from flask import jsonify, request
import re

def add_study_tasks(connection, subject_id, text, stamp):
    for line in text.splitlines():
        body=re.sub(r'^\s*(?:[-*•]\s*|\[ \]\s*)','',line).strip()
        if body:
            connection.execute('INSERT INTO home_tasks(body,subject_id,created_at) VALUES(?,?,?)',(body,subject_id,stamp))

def prune_completed(connection):
    connection.execute("""DELETE FROM home_tasks WHERE completed=1 AND id NOT IN
        (SELECT id FROM home_tasks WHERE completed=1 ORDER BY completed_at DESC,id DESC LIMIT 10)""")


def board_tasks(connection):
    return [dict(row) for row in connection.execute('SELECT * FROM home_tasks ORDER BY completed,completed_at DESC,id DESC')]



def register_home_tasks(app, db):
    with db() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS home_tasks (
            id INTEGER PRIMARY KEY, body TEXT NOT NULL, completed INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL, completed_at TEXT)""")

        if 'subject_id' not in {r['name'] for r in connection.execute('PRAGMA table_info(home_tasks)')}:
            connection.execute('ALTER TABLE home_tasks ADD COLUMN subject_id INTEGER REFERENCES subjects(id) ON DELETE SET NULL')
        connection.execute('CREATE TABLE IF NOT EXISTS board_migrations (name TEXT PRIMARY KEY)')
        if not connection.execute("SELECT name FROM board_migrations WHERE name='note-todo-v1'").fetchone():
            # Import only currently outstanding note TODOs, never resurrect consumed tasks.
            subjects=connection.execute('SELECT id,todo_consumed_at FROM subjects').fetchall()
            for subject in subjects:
                note=connection.execute('''SELECT todo,todo_updated_at FROM notes WHERE subject_id=? AND todo_updated_at>?
                    ORDER BY todo_updated_at DESC,id DESC LIMIT 1''',(subject['id'],subject['todo_consumed_at'])).fetchone()
                if note and note['todo'].strip():add_study_tasks(connection,subject['id'],note['todo'],note['todo_updated_at'])
            for note in connection.execute("SELECT todo,updated_at FROM notes WHERE subject_id IS NULL AND trim(todo)<>''").fetchall():
                add_study_tasks(connection,None,note['todo'],note['updated_at'])
            connection.execute("INSERT INTO board_migrations(name) VALUES('note-todo-v1')")

        prune_completed(connection)

    @app.route('/api/home-tasks', methods=['GET', 'POST'])
    def home_tasks():
        with db() as connection:
            if request.method == 'GET':
                return jsonify(tasks=[dict(row) for row in connection.execute('SELECT * FROM home_tasks ORDER BY completed,completed_at DESC,id DESC')])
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
        if not isinstance(data, dict) or not ('completed' in data or 'body' in data) or ('completed' in data and type(data['completed']) is not bool):
            return jsonify(error='Choose whether the task is completed.'), 400
        if 'body' in data and (not isinstance(data['body'], str) or not 1 <= len(data['body'].strip()) <= 10000):
            return jsonify(error='Enter a task up to 10000 characters.'), 400
        with db() as connection:
            row = connection.execute('SELECT * FROM home_tasks WHERE id=?', (task_id,)).fetchone()
            if not row:
                return jsonify(error='Task not found.'), 404
            if 'body' in data:
                connection.execute('UPDATE home_tasks SET body=? WHERE id=?', (data['body'].strip(), task_id))
            if 'completed' in data:
                done = data['completed']
                stamp = (row['completed_at'] if row['completed'] else datetime.now(timezone.utc).isoformat()) if done else None
                connection.execute('UPDATE home_tasks SET completed=?,completed_at=? WHERE id=?', (int(done), stamp, task_id))
            prune_completed(connection)
            return jsonify(task=dict(connection.execute('SELECT * FROM home_tasks WHERE id=?', (task_id,)).fetchone()))

    @app.delete('/api/home-tasks/<int:task_id>')
    def delete_home_task(task_id):
        with db() as connection:
            deleted = connection.execute('DELETE FROM home_tasks WHERE id=?', (task_id,))
            if not deleted.rowcount:
                return jsonify(error='Task not found.'), 404
            return jsonify(ok=True)
