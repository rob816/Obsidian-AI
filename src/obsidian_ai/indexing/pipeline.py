"""IndexPipeline: reconcile_full_vault() / reindex_path() / delete_path() — shared by CLI and watcher.

No FastMCP or watchdog.Observer imports here — this must be importable and runnable standalone.
"""
