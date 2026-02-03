import hashlib

from registry import WorkerRegistry

class Router:
    """
    Routes users to core workers based on Rendezvous Hashing.

    Each user consistently maps to the same worker unless the set of workers changes.
    """
    def __init__(self, registry: WorkerRegistry):
        self.registry = registry

    def get_worker(self, user_id: str) -> str | None:
        workers = self.registry.workers
        if not workers:
            return None
        
        return self._hrw(user_id, workers)
    
    def _hrw(self, user_id: str, workers: set[str]) -> str:
        """Highest Random Weight - pick worker with highest hash score."""                  
        def score(worker: str) -> int:                                                      
            combined = f"{user_id}:{worker}"                                                
            return int(hashlib.sha256(combined.encode()).hexdigest(), 16)                   
                                                                                            
        return max(workers, key=score)