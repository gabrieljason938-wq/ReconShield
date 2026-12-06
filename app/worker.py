"""
Shim for running worker as python -m app.worker when PYTHONPATH includes backend/.
"""
from backend.app.worker import (
    AssessmentWorker,
    run_worker_process,
)

__all__ = ["AssessmentWorker", "run_worker_process"]

if __name__ == "__main__":
    import asyncio
    import sys
    try:
        asyncio.run(run_worker_process())
    except KeyboardInterrupt:
        sys.exit(0)
