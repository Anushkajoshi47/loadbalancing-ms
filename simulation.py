# simulation.py
# Main SimPy discrete-event simulation
# Models: Poisson arrivals, exponential service times, adaptive load balancing

import simpy
import random
import json
import numpy as np
from algorithms import LoadBalancer

# ─────────────────────────────────────────────
# CONFIGURATION
# ─────────────────────────────────────────────
RANDOM_SEED     = 42
SIM_DURATION    = 3600       # 60 minutes in seconds
ARRIVAL_RATE    = 0.8        # requests per second (Poisson λ)
LOG_INTERVAL    = 60         # snapshot every 60 seconds

# 5 heterogeneous cloud servers: (name, max_queue, capacity_weight)
SERVER_CONFIG = [
    ("Server-A", 20, 3),   # High capacity
    ("Server-B", 15, 2),   # Medium
    ("Server-C", 15, 2),   # Medium
    ("Server-D", 10, 1),   # Low
    ("Server-E", 10, 1),   # Low
]

# ─────────────────────────────────────────────
# SERVER MODEL
# ─────────────────────────────────────────────
class CloudServer:
    def __init__(self, env, name, max_queue, capacity_weight):
        self.env             = env
        self.name            = name
        self.max_queue       = max_queue
        self.capacity_weight = capacity_weight
        self.active_requests = 0
        self.total_served    = 0
        self.load_history    = []  # [(time, load_fraction)]

    def is_available(self):
        return self.active_requests < self.max_queue

    def process_request(self, request_id):
        """Simulate processing one request."""
        self.active_requests += 1
        # Exponential service time: faster for higher-capacity servers
        service_time = random.expovariate(0.2 * self.capacity_weight)
        yield self.env.timeout(service_time)
        self.active_requests -= 1
        self.total_served    += 1

    def snapshot(self):
        """Record current load."""
        load = self.active_requests / self.max_queue
        self.load_history.append((self.env.now, round(load, 4)))


# ─────────────────────────────────────────────
# SIMULATION PROCESSES
# ─────────────────────────────────────────────
def request_generator(env, balancer, stats):
    """
    Generate requests following a Poisson process.
    Inter-arrival time = Exponential(1/λ)
    Load increases after t=1800s to stress-test algorithm switching.
    """
    request_id = 0
    while True:
        # Increase load in second half to trigger algorithm switches
        current_rate = ARRIVAL_RATE * (2.5 if env.now > 1800 else 1.0)
        inter_arrival = random.expovariate(current_rate)
        yield env.timeout(inter_arrival)

        request_id += 1
        server = balancer.get_server(env.now)

        if server is None:
            stats["dropped"] += 1
            stats["drop_times"].append(env.now)
        else:
            stats["accepted"] += 1
            arrival_time = env.now
            env.process(handle_request(env, server, request_id, arrival_time, stats))


def handle_request(env, server, request_id, arrival_time, stats):
    """Process a single request and log response time."""
    yield from server.process_request(request_id)
    response_time = env.now - arrival_time
    stats["response_times"].append(round(response_time, 4))


def snapshot_logger(env, servers):
    """Periodically log server loads for graphing."""
    while True:
        for s in servers:
            s.snapshot()
        yield env.timeout(LOG_INTERVAL)


# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────
def run_simulation():
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    env = simpy.Environment()

    # Create servers
    servers = [
        CloudServer(env, name, mq, cw)
        for name, mq, cw in SERVER_CONFIG
    ]

    # Create balancer
    balancer = LoadBalancer(servers)
    balancer.algorithm_log.append((0, "Round Robin"))  # initial state

    # Stats collector
    stats = {
        "accepted"      : 0,
        "dropped"       : 0,
        "response_times": [],
        "drop_times"    : [],
    }

    # Start processes
    env.process(request_generator(env, balancer, stats))
    env.process(snapshot_logger(env, servers))

    # Run
    print(f"Running simulation for {SIM_DURATION // 60} minutes...")
    env.run(until=SIM_DURATION)
    print("Simulation complete.\n")

    # ── Summary ──────────────────────────────
    total = stats["accepted"] + stats["dropped"]
    avg_rt = np.mean(stats["response_times"]) if stats["response_times"] else 0
    p95_rt = np.percentile(stats["response_times"], 95) if stats["response_times"] else 0

    print(f"  Total requests   : {total}")
    print(f"  Accepted         : {stats['accepted']}")
    print(f"  Dropped          : {stats['dropped']} ({100*stats['dropped']/max(total,1):.1f}%)")
    print(f"  Avg response time: {avg_rt:.2f}s")
    print(f"  P95 response time: {p95_rt:.2f}s")
    print()
    print("  Algorithm switches:")
    for t, algo in balancer.algorithm_log:
        print(f"    t={int(t):4d}s → {algo}")

    # ── Export results ─────────────────────────
    results = {
        "stats"         : {
            "total"   : total,
            "accepted": stats["accepted"],
            "dropped" : stats["dropped"],
            "avg_response_time": round(avg_rt, 4),
            "p95_response_time": round(p95_rt, 4),
        },
        "algorithm_log" : balancer.algorithm_log,
        "server_loads"  : {
            s.name: s.load_history for s in servers
        },
        "response_times": stats["response_times"],
        "drop_times"    : stats["drop_times"],
    }

    with open("report_data.json", "w") as f:
        json.dump(results, f, indent=2)
    print("\nData saved to report_data.json")

    return results


if __name__ == "__main__":
    run_simulation()
