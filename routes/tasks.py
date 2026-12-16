"""The worker endpoint Cloud Tasks calls.

Cloud Tasks delivers an HTTP POST carrying an OIDC token minted for our own
service account. This endpoint verifies that token, so the queue is the only
thing that can run a task -- the URL being reachable is not authorisation.

The handler runs in the same codebase as the API. On Cloud Run it is deployed
as a second service from the same image, which keeps worker code and request
code from drifting apart.
"""

import json

from flask import Blueprint, current_app, jsonify, request

from utils.tasks import TaskError, get_handler

tasks_bp = Blueprint('tasks', __name__)


def _verify_caller():
    """Confirm the request carries a valid OIDC token from our queue.

    Returns None when the caller is legitimate, or an error response.

    Verification is skipped only when TASKS_REQUIRE_AUTH is false, which is
    the case in tests and local development. It must never be false in
    production: without it, anyone who learns the URL can drive the pipeline.
    """
    if not current_app.config.get('TASKS_REQUIRE_AUTH', True):
        return None

    header = request.headers.get('Authorization', '')
    if not header.startswith('Bearer '):
        return jsonify({'error': 'Unauthorized'}), 401

    token = header.split(' ', 1)[1]
    expected_sa = current_app.config.get('TASKS_SERVICE_ACCOUNT')
    audience = current_app.config.get('TASKS_WORKER_URL')

    try:
        from google.auth.transport import requests as google_requests
        from google.oauth2 import id_token

        claims = id_token.verify_oauth2_token(
            token, google_requests.Request(), audience=audience
        )
    except Exception as exc:
        current_app.logger.warning(f'task auth failed: {exc}')
        return jsonify({'error': 'Unauthorized'}), 401

    if expected_sa and claims.get('email') != expected_sa:
        current_app.logger.warning(
            f'task auth: unexpected caller {claims.get("email")!r}'
        )
        return jsonify({'error': 'Unauthorized'}), 403

    return None


@tasks_bp.route('/<task_name>', methods=['POST'])
def run_task(task_name):
    """Execute one queued task.

    Status codes matter here, because Cloud Tasks reads them:

        200  done. The task is removed from the queue.
        400  the task is malformed and will never succeed. Do not retry.
        500  transient. Retry with backoff, up to the queue's limit, then
             dead-letter it.
    """
    denied = _verify_caller()
    if denied:
        return denied

    try:
        handler = get_handler(task_name)
    except TaskError:
        # An unknown task name cannot become known by retrying.
        current_app.logger.error(f'unknown task delivered: {task_name!r}')
        return jsonify({'error': 'Unknown task', 'task': task_name}), 400

    try:
        payload = request.get_json(silent=True) or {}
    except Exception:
        payload = {}

    if not isinstance(payload, dict):
        return jsonify({'error': 'Payload must be a JSON object'}), 400

    try:
        handler(payload)
    except Exception as exc:
        # Let Cloud Tasks retry. The handler has already recorded the failure
        # on the row, so the customer sees an honest state in the meantime.
        current_app.logger.exception(f'task {task_name} failed: {exc}')
        return jsonify({'error': 'Task failed', 'task': task_name}), 500

    return jsonify({'ok': True, 'task': task_name}), 200


@tasks_bp.route('/_registered', methods=['GET'])
def list_registered():
    """What this deployment can run. Useful when a task dead-letters after a
    rename and nobody can remember which names are live.

    Behind the same caller check as the tasks themselves: the list of what
    the worker runs is a map of the system, and nobody on the internet needs
    one."""
    denied = _verify_caller()
    if denied:
        return denied

    from utils.tasks import registered_tasks

    return jsonify({'tasks': sorted(registered_tasks())}), 200
