"""Background work.

The evidence pipeline runs here rather than inside an HTTP request. Reasoning
in docs/ARCHITECTURE.md §2; the short version is that calling a model inside
a request holds a server thread for seconds, caps throughput at roughly ten
uploads a second per instance, and lets one slow model response make *login*
slow because the same thread pool serves both.

Same shape as utils/storage.py: one interface, swappable backends.

    cloud_tasks   Google Cloud Tasks. Production. A managed push queue with
                  retries, backoff and dead-lettering, delivering to an HTTP
                  endpoint that is just another Cloud Run service.
    inline        Runs the handler immediately, in-process. Tests and local
                  development, so the whole pipeline is exercised without a
                  queue, a worker, or credentials.

Handlers are registered by name and dispatched by name, so a queued task is a
small JSON payload rather than a pickled function -- readable in the Cloud
Tasks console, and safe to replay.
"""

import json
import os
from abc import ABC, abstractmethod

from flask import current_app

#: name -> callable(payload: dict) -> None
_HANDLERS = {}

#: How many times Cloud Tasks retries before a task is considered dead. The
#: handlers are idempotent, so retrying is always safe; losing a customer's
#: receipt is not.
MAX_ATTEMPTS = 5


class TaskError(Exception):
    """Raised when a task cannot be queued."""


def task(name):
    """Register a handler under a stable name.

    The name is written into the queued payload and must not change once
    tasks carrying it might be in flight -- renaming a handler strands every
    task already queued under the old name.
    """
    def decorator(fn):
        if name in _HANDLERS and _HANDLERS[name] is not fn:
            raise TaskError(f'duplicate task handler: {name!r}')
        _HANDLERS[name] = fn
        fn.task_name = name
        return fn
    return decorator


def get_handler(name):
    handler = _HANDLERS.get(name)
    if handler is None:
        raise TaskError(f'unknown task: {name!r}')
    return handler


def registered_tasks():
    return dict(_HANDLERS)


# --------------------------------------------------------------------------
# Backends
# --------------------------------------------------------------------------

class QueueBackend(ABC):
    name = 'abstract'

    @abstractmethod
    def enqueue(self, task_name, payload):
        ...


class InlineBackend(QueueBackend):
    """Runs the handler immediately, in the calling process.

    A real implementation of the contract, not a stub: the handler runs, its
    exceptions propagate, and the database sees the same writes it would in
    production. That is what lets the pipeline be tested end to end without a
    queue.

    Enqueued tasks are also recorded, so tests can assert what *would* have
    been queued without caring what the handler did.
    """

    name = 'inline'

    def __init__(self):
        self.queued = []

    def enqueue(self, task_name, payload):
        self.queued.append({'task': task_name, 'payload': payload})
        get_handler(task_name)(payload)


class CollectingBackend(InlineBackend):
    """Records tasks without running them.

    For tests that want to assert a task was queued while keeping the handler
    out of the way.
    """

    name = 'collecting'

    def enqueue(self, task_name, payload):
        get_handler(task_name)  # fail fast on a typo'd task name
        self.queued.append({'task': task_name, 'payload': payload})


class CloudTasksBackend(QueueBackend):
    """Google Cloud Tasks.

    Delivers an HTTP POST to the worker endpoint carrying an OIDC token, so
    the worker can prove the request came from our own queue rather than from
    the internet. Retries, backoff and dead-lettering are queue configuration,
    not application code.
    """

    name = 'cloud_tasks'

    def __init__(self, project, location, queue, worker_url, service_account):
        missing = [
            key for key, value in {
                'TASKS_PROJECT': project,
                'TASKS_LOCATION': location,
                'TASKS_QUEUE': queue,
                'TASKS_WORKER_URL': worker_url,
                'TASKS_SERVICE_ACCOUNT': service_account,
            }.items() if not value
        ]
        if missing:
            raise TaskError(f'Cloud Tasks is not configured: {", ".join(missing)}')

        self.project = project
        self.location = location
        self.queue = queue
        self.worker_url = worker_url.rstrip('/')
        self.service_account = service_account
        self._client = None

    def _get_client(self):
        if self._client is None:
            # Imported lazily so tests and CI need no Google SDK resolved at
            # import time.
            from google.cloud import tasks_v2

            self._client = tasks_v2.CloudTasksClient()
        return self._client

    def enqueue(self, task_name, payload):
        get_handler(task_name)  # fail fast rather than queueing an unroutable task

        client = self._get_client()
        parent = client.queue_path(self.project, self.location, self.queue)
        url = f'{self.worker_url}/internal/tasks/{task_name}'

        request_task = {
            'http_request': {
                'http_method': 'POST',
                'url': url,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps(payload).encode(),
                'oidc_token': {
                    'service_account_email': self.service_account,
                    'audience': self.worker_url,
                },
            }
        }

        # Cloud Tasks deduplicates on task name when one is supplied. We do not
        # set one: dedup windows are an hour, and a legitimate re-queue of the
        # same receipt (a retry after a failed extraction) must not be dropped.
        # Idempotency is the handler's job instead -- see handlers/.
        client.create_task(request={'parent': parent, 'task': request_task})


# --------------------------------------------------------------------------
# Backend selection
# --------------------------------------------------------------------------

def _build_backend(app):
    backend = (app.config.get('TASK_BACKEND') or 'cloud_tasks').strip().lower()
    if backend == 'inline':
        return InlineBackend()
    if backend == 'collecting':
        return CollectingBackend()
    if backend == 'cloud_tasks':
        return CloudTasksBackend(
            project=app.config.get('TASKS_PROJECT'),
            location=app.config.get('TASKS_LOCATION'),
            queue=app.config.get('TASKS_QUEUE'),
            worker_url=app.config.get('TASKS_WORKER_URL'),
            service_account=app.config.get('TASKS_SERVICE_ACCOUNT'),
        )
    raise TaskError(f'unknown TASK_BACKEND: {backend!r}')


def get_queue():
    app = current_app._get_current_object()
    if not hasattr(app, '_zeno_queue'):
        app._zeno_queue = _build_backend(app)
    return app._zeno_queue


def reset_queue():
    """Drop the cached backend. Tests use this to isolate queue state."""
    app = current_app._get_current_object()
    if hasattr(app, '_zeno_queue'):
        del app._zeno_queue


def enqueue(task_name, payload):
    """Queue a task by name.

    Payload must be JSON-serialisable and small: identifiers, never documents.
    The handler reads whatever it needs from the database, so a task that sits
    in the queue for a minute still acts on current data.
    """
    try:
        json.dumps(payload)
    except (TypeError, ValueError) as exc:
        raise TaskError(f'task payload for {task_name!r} is not JSON: {exc}') from exc
    return get_queue().enqueue(task_name, payload)
