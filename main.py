import time
import json
from environment import SimulationEnvironment
from parser import parse_command
from planner import TaskPlanner


def print_execution_summary(planner):
    print("\n=== EXECUTION PLAN ===")

    # 🔹 Tasks
    task_str = []
    for t in planner.tasks:
        shape = t["shape"] if t["shape"] != "all" else "objects"
        task_str.append(f"{t['color']} {shape}")
    print("Picking:", ", ".join(task_str))

    # 🔹 Bin mapping
    print("Routing:")
    for k, v in planner.bin_map.items():
        print(f"  {k} → {v}")

    # 🔹 Total objects
    print("Total objects:", planner.total_objects)

    print("======================\n")


def main():

    print("\n=== VLA Command Interface ===")
    print("Type your command (or 'exit' to quit)\n")

    while True:
        cmd = input("Enter command: ")

        if cmd.lower() in ["exit", "quit"]:
            break

      
        parsed = parse_command(cmd)

        if parsed is None:
            print("❌ Invalid command\n")
            continue

        print("\n✅ Parsed:")
        print(json.dumps(parsed, indent=2))

       
        planner = TaskPlanner(parsed)

       
        print_execution_summary(planner)

        
        env = SimulationEnvironment(gui=True)
        env.planner = planner 
        env.start()

        print("Simulation running... Press Ctrl+C to stop\n")

        try:
            while True:
                env.step()
                time.sleep(1 / 240)

        except KeyboardInterrupt:
            print("\nStopping simulation...")
            env.stop()
            print("\n--- Simulation Ended ---\n")


if __name__ == "__main__":
    main()