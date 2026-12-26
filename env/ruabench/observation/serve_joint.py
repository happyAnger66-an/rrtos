"""RPent facade with RUABench's direct joint controller (no cuRobo planner)."""
import os
import sys
import threading

from robots._ruabench_common.env_server import RUABenchEnvFacade
from ruabench.env.session import SimulationSession, configure_warp_cache
from ruabench.runner import resolve_episode
from ruabench.runner.cli import episode_parser
from ruabench.runner.environment import RUABenchEnvironment
from ruabench.runner.interactive import InteractiveBridgeGroup


def main():
    options = vars(episode_parser().parse_args(sys.argv[1:]))
    config = resolve_episode(options, parallel=True)
    configure_warp_cache()
    bridge = InteractiveBridgeGroup(1, plan_paths=False)
    facade = RUABenchEnvFacade(bridge)
    session = SimulationSession()
    env = RUABenchEnvironment(session, config, command_bridge=bridge)
    session.parallel = env
    session.exit_code = 1
    server = threading.Thread(target=facade.serve, kwargs=dict(
        transport="http", host="127.0.0.1", port=int(os.environ["OBS_PORT"]), parent_watch=False
    ), daemon=True)
    server.start()
    try:
        report = env.run()
        session.exit_code = int(not report["valid"])
        if report["valid"]:
            facade.wait_for_controllers()
        return session.exit_code
    finally:
        bridge.close()
        facade._shutdown_event.set()
        server.join(5)
        session.close()


if __name__ == "__main__":
    sys.exit(main())
