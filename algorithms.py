# algorithms.py
# Three load balancing algorithms that the simulation switches between

class LoadBalancer:
    def __init__(self, servers):
        self.servers = servers
        self.rr_index = 0  # Round Robin pointer
        self.current_algorithm = "Round Robin"
        self.algorithm_log = []  # (time, algorithm)

    def select_algorithm(self, env_time):
        """
        Adaptive switching logic based on average system load.
        < 40%  load  → Round Robin
        40-75% load  → Least Connections
        > 75%  load  → Weighted Dynamic
        """
        avg_load = self._average_load()

        if avg_load < 0.40:
            new_algo = "Round Robin"
        elif avg_load < 0.75:
            new_algo = "Least Connections"
        else:
            new_algo = "Weighted Dynamic"

        if new_algo != self.current_algorithm:
            self.current_algorithm = new_algo
            self.algorithm_log.append((env_time, new_algo))

        return new_algo

    def get_server(self, env_time):
        """Return the best server based on current algorithm."""
        algo = self.select_algorithm(env_time)
        available = [s for s in self.servers if s.is_available()]

        if not available:
            return None  # All servers full → drop request

        if algo == "Round Robin":
            return self._round_robin(available)
        elif algo == "Least Connections":
            return self._least_connections(available)
        else:
            return self._weighted_dynamic(available)

    def _round_robin(self, available):
        """Cycle through servers in order, ignoring load."""
        server = available[self.rr_index % len(available)]
        self.rr_index += 1
        return server

    def _least_connections(self, available):
        """Pick server with fewest active connections."""
        return min(available, key=lambda s: s.active_requests)

    def _weighted_dynamic(self, available):
        """
        Score = capacity_weight / (active_requests + 1)
        Higher score = better candidate.
        Favors faster servers when system is under heavy load.
        """
        def score(s):
            return s.capacity_weight / (s.active_requests + 1)
        return max(available, key=score)

    def _average_load(self):
        """Average utilization across all servers (0.0 to 1.0)."""
        if not self.servers:
            return 0
        loads = [s.active_requests / s.max_queue for s in self.servers]
        return sum(loads) / len(loads)
