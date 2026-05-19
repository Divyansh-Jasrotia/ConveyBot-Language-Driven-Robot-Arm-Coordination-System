import subprocess
import json
import re


VALID_SHAPES = ["sphere", "cube", "cylinder", "all"]
VALID_COLORS = ["red", "green", "blue", "all"]


def preprocess(command: str):
    return command.lower().strip()


def query_llm(prompt: str) -> str:
    result = subprocess.run(
        ["ollama", "run", "mistral"],
        input=prompt.encode(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    return result.stdout.decode()


def extract_json(text: str):
    try:
        return json.loads(text)
    except:
        pass

    try:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start != -1 and end != -1:
            return json.loads(text[start:end])
    except:
        pass

    return None


def fallback_parse(command: str):

    tasks = []
    bin_map = {}

    # --- TASK EXTRACTION ---
    task_matches = re.findall(r"(red|blue|green)\s+(sphere|cube|cylinder)s?", command)
    for color, shape in task_matches:
        tasks.append({"shape": shape, "color": color})

    # --- SHAPE ONLY DETECTION (NEW) ---
    shape_only = re.findall(r"(sphere|cube|cylinder)s?", command)

    if len(tasks) == 0 and len(shape_only) > 0:
        for shape in shape_only:
            tasks.append({"shape": shape, "color": "all"})

  
    tokens = command.split()

    for i in range(len(tokens) - 2):
        if (
            tokens[i] in VALID_COLORS
            and tokens[i + 1] == "in"
            and tokens[i + 2] in VALID_COLORS
        ):
            bin_map[tokens[i]] = tokens[i + 2]

    match = re.search(r"(put|place|drop|move|send|sort).*in\s+(red|blue|green)", command)

    if match and len(bin_map) == 0:
        target = match.group(2)
        for c in ["red", "green", "blue"]:
            bin_map[c] = target

    # fallback tasks
    if len(tasks) == 0:
        tasks = [{"shape": "all", "color": "all"}]

    return {
        "tasks": tasks,
        "bin_map": bin_map,
        "total_objects": None
    }


\
def validate_and_fix(data: dict):

    if not isinstance(data, dict):
        return None

    # ---- TASKS ----
    if "tasks" not in data or data["tasks"] is None:
        data["tasks"] = []

    if isinstance(data["tasks"], dict):
        data["tasks"] = [data["tasks"]]

    if not isinstance(data["tasks"], list):
        return None

    fixed_tasks = []

    for t in data["tasks"]:
        if not isinstance(t, dict):
            continue

        shape = t.get("shape", "all")
        color = t.get("color", "all")

        
        if isinstance(shape, str) and shape.endswith("s"):
            shape = shape[:-1]

        if shape not in VALID_SHAPES:
            continue
        if color not in VALID_COLORS:
            continue

        fixed_tasks.append({"shape": shape, "color": color})

    if len(fixed_tasks) == 0:
        fixed_tasks = [{"shape": "all", "color": "all"}]

    data["tasks"] = fixed_tasks

    
    if "bin_map" not in data or data["bin_map"] is None:
        data["bin_map"] = {}

    if not isinstance(data["bin_map"], dict):
        return None

    fixed_map = {}
    for k, v in data["bin_map"].items():
        if k in VALID_COLORS and v in VALID_COLORS:
            fixed_map[k] = v

    data["bin_map"] = fixed_map

    # ---- TOTAL OBJECTS ----
    if "total_objects" not in data:
        data["total_objects"] = None

    if data["total_objects"] is not None and not isinstance(data["total_objects"], int):
        data["total_objects"] = None

    return data


def parse_command(command: str):

    command = preprocess(command)

    prompt = f"""
You are a strict JSON parser.

Extract structured parameters.

Rules:
- Allowed shapes: sphere, cube, cylinder, all
- Allowed colors: red, green, blue, all
- Multiple tasks allowed
- Return ONLY valid JSON

IMPORTANT:
- "tasks" MUST be a LIST
- Each task = one (shape, color)
- If "and" is used → create multiple tasks
- Words like put/place/drop/move/send/sort/assign mean bin mapping

SYNONYMS:
- ball = sphere
- balls = sphere
- box = cube
- boxes = cube
- block = cube
- blocks = cube

NUMBERS:
- Extract numbers as total_objects if present

IMPLICIT RULE:
- "put them in X" → apply to all selected colors

FALLBACK:
- If command is incomplete → return shape="all", color="all"

Format:
{{
  "tasks": [
    {{"shape": "sphere", "color": "red"}}
  ],
  "bin_map": {{}},
  "total_objects": null
}}

Examples:

Command: "Pick all spheres"
Output: {{"tasks":[{{"shape":"sphere","color":"all"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick red objects"
Output: {{"tasks":[{{"shape":"all","color":"red"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick blue cubes"
Output: {{"tasks":[{{"shape":"cube","color":"blue"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick"
Output: {{"tasks":[{{"shape":"all","color":"all"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick red spheres and blue cubes"
Output: {{"tasks":[{{"shape":"sphere","color":"red"}},{{"shape":"cube","color":"blue"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick red objects and blue objects"
Output: {{"tasks":[{{"shape":"all","color":"red"}},{{"shape":"all","color":"blue"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick red balls and blue boxes"
Output: {{"tasks":[{{"shape":"sphere","color":"red"}},{{"shape":"cube","color":"blue"}}],"bin_map":{{}},"total_objects":null}}

Command: "Pick 5 red spheres"
Output: {{"tasks":[{{"shape":"sphere","color":"red"}}],"bin_map":{{}},"total_objects":5}}

Command: "Put green objects in blue bin"
Output: {{"tasks":[{{"shape":"all","color":"all"}}],"bin_map":{{"green":"blue"}},"total_objects":null}}

Command: "Pick red spheres and put them in green bin"
Output: {{"tasks":[{{"shape":"sphere","color":"red"}}],"bin_map":{{"red":"green"}},"total_objects":null}}

Command: "Pick red spheres and blue cubes and put red in green and blue in red"
Output: {{"tasks":[{{"shape":"sphere","color":"red"}},{{"shape":"cube","color":"blue"}}],
"bin_map":{{"red":"green","blue":"red"}},
"total_objects":null}}

Command: "Take cylinders and put them in green"
Output: {{"tasks":[{{"shape":"cylinder","color":"all"}}],
"bin_map":{{"red":"green","blue":"green","green":"green"}},
"total_objects":null}}

Now parse:

Command: "{command}"
"""

    output = query_llm(prompt)

    data = extract_json(output)

    if data is None:
        print("⚠️ LLM failed, using fallback parser...")
        data = fallback_parse(command)

    data = validate_and_fix(data)

    return data


if __name__ == "__main__":
    while True:
        cmd = input("\nEnter command: ")

        if cmd.lower() in ["exit", "quit"]:
            break

        result = parse_command(cmd)

        if result is None:
            print("❌ Invalid command")
        else:
            print("✅ Parsed:")
            print(json.dumps(result, indent=2))