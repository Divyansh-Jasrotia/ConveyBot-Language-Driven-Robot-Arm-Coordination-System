# Multi-Agent VLA Coordination System

A Vision-Language-Action (VLA) simulation system where two robotic arms collaborate on a conveyor belt to pick, classify, and sort objects into colored bins — controlled via natural language commands parsed by a local LLM (Mistral via Ollama).

---

## Features

- **Natural Language Command Interface** — Type commands like *"Pick red spheres and put them in green bin"* and the system parses and executes them.
- **Dual-Robot Coordination** — Robot 1 picks objects from the conveyor; Robot 2 receives and sorts them into bins.
- **Real-Time Vision Monitor** — A YOLOv8-powered OpenCV window overlays object labels and pick status on a live simulation camera feed.
- **LLM-Powered Parser** — Uses Mistral (via Ollama) with a rule-based fallback parser for robust command understanding.
- **PyBullet Physics Simulation** — Full rigid-body simulation with Kuka IIWA robot arms, conveyor belt, and colored bins.

---

## Project Structure

```
.
├── main.py           # Entry point — command loop and simulation runner
├── parser.py         # LLM + fallback command parser
├── planner.py        # Task planner — pick logic and bin routing
├── environment.py    # PyBullet simulation environment and robot control
├── vision.py         # YOLOv8 vision module with OpenCV overlay
├── yolov8n.pt        # YOLOv8 nano model weights
└── requirements.txt
```

---

## Requirements

- Python 3.8+
- [Ollama](https://ollama.com/) with the `mistral` model pulled locally
- CUDA-compatible GPU (optional, but recommended for faster YOLOv8 inference)

---

## Installation

```bash
# 1. Clone the repository
git clone <your-repo-url>
cd <repo-folder>

# 2. Install Python dependencies
pip install -r requirements.txt

# 3. Pull the Mistral model via Ollama
ollama pull mistral
```

---

## Usage

```bash
python main.py
```

You will be prompted to enter a natural language command. Examples:

| Command | Behavior |
|---|---|
| `Pick all red objects` | Picks every red object on the belt |
| `Pick blue spheres` | Picks only blue spheres |
| `Pick red spheres and blue cubes` | Picks two categories |
| `Pick 5 green cylinders` | Stops after 5 objects |
| `Put green objects in blue bin` | Routes green → blue bin |
| `Pick red spheres and put them in green bin` | Combined pick + route |

Press **Ctrl+C** during simulation to stop and return to the command prompt.

---

## How It Works

1. **Parser** (`parser.py`) sends the command to Mistral via Ollama and extracts a structured JSON plan (`tasks`, `bin_map`, `total_objects`). Falls back to regex if the LLM fails.
2. **Planner** (`planner.py`) uses the parsed plan to decide which objects to pick (`should_pick`) and where to route them (`get_target_bin`).
3. **Environment** (`environment.py`) runs the PyBullet simulation — spawning objects on the conveyor, executing IK-based arm motions, and transferring objects between robots.
4. **Vision** (`vision.py`) runs YOLOv8 inference in a background thread on a camera feed rendered by PyBullet, displaying results in an OpenCV window.

---

## Notes

- The simulation uses the **Kuka IIWA** URDF bundled with `pybullet_data`.
- Object shapes are randomly assigned from `{sphere, cube, cylinder}` and colors from `{red, green, blue}`.
- YOLOv8 detects general objects; color/shape labeling is overlaid from simulation ground truth.
