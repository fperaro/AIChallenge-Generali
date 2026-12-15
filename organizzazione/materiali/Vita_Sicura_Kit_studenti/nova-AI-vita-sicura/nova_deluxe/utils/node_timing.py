import time
from typing import Any, Dict, List, Optional
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler


class NodeTimingHandler(BaseCallbackHandler):
    """Records the wall-clock time spent by each langgraph node (agent) in one graph run.

    Pass it in the invoke config: config={"callbacks": [handler]}. It also follows nodes
    of subgraphs. Nodes can run more than once (loops), so every execution is kept.
    """

    def __init__(self):
        self._started: Dict[UUID, tuple] = {}
        self.timings: List[tuple] = []  # (node name, seconds), in completion order

    @staticmethod
    def _is_node_run(name: Optional[str], metadata: Optional[Dict[str, Any]]) -> bool:
        # The run of the node itself is named like the node; inner runnables share the
        # metadata but not the name.
        return bool(metadata) and name is not None and metadata.get("langgraph_node") == name

    def on_chain_start(self, serialized, inputs, *, run_id, metadata=None, name=None, **kwargs):
        if self._is_node_run(name, metadata):
            self._started[run_id] = (name, time.perf_counter())

    def _finish(self, run_id: UUID):
        started = self._started.pop(run_id, None)
        if started:
            self.timings.append((started[0], time.perf_counter() - started[1]))

    def on_chain_end(self, outputs, *, run_id, **kwargs):
        self._finish(run_id)

    def on_chain_error(self, error, *, run_id, **kwargs):
        self._finish(run_id)

    def summary(self) -> str:
        if not self.timings:
            return "no node executed"
        lines = [f"  {name}: {seconds:.3f}s" for name, seconds in self.timings]
        return "Node timings:\n" + "\n".join(lines)
