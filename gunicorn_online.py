"""One process is intentional: the bounded transient store is process-local."""
import os
bind = "0.0.0.0:" + os.environ.get("PORT", "8000")
workers = 1
worker_class = "gthread"
threads = 4
timeout = 45
graceful_timeout = 15
keepalive = 5
accesslog = "-"
errorlog = "-"
# Do not recycle workers on a request count: that would discard active games.
