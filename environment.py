import pybullet as p
import pybullet_data
import numpy as np
import random
import time
import math

from vision import VisionModule


COLORS = {
    "red": [1, 0, 0, 1],
    "green": [0, 1, 0, 1],
    "blue": [0, 0, 1, 1],
}

TOTAL_OBJECTS = 10
BELT_SPEED = 0.065
SPAWN_X = -2.5
PICK_ZONE_X = 0.25
SPAWN_GAP = 0.8

CONVEYOR_Y = 0.25
SAFE_HEIGHT = 1.0


class RobotArm:
    END_EFFECTOR_LINK = 6

    def __init__(self, robot_id):
        self.robot_id = robot_id
        self.joints = [
            j for j in range(p.getNumJoints(robot_id))
            if p.getJointInfo(robot_id, j)[2] == p.JOINT_REVOLUTE
        ]

    def _ik_step(self, target, steps):
        target = [target[0], target[1], max(target[2], 0.45)]
        joints = p.calculateInverseKinematics(
            self.robot_id, self.END_EFFECTOR_LINK, target
        )
        for _ in range(steps):
            for j, a in zip(self.joints, joints):
                p.setJointMotorControl2(
                    self.robot_id, j,
                    p.POSITION_CONTROL,
                    targetPosition=a,
                    force=200
                )
            p.stepSimulation()
            time.sleep(1 / 300)

    def move_to(self, target, steps=60):
        tx, ty, tz = target[0], target[1], max(target[2], 0.45)

        ee_state = p.getLinkState(self.robot_id, self.END_EFFECTOR_LINK)
        cx, cy, cz = ee_state[4]

        if cz < SAFE_HEIGHT - 0.05:
            self._ik_step([cx, cy, SAFE_HEIGHT], steps=40)

        if abs(tx - cx) > 0.05 or abs(ty - cy) > 0.05:
            self._ik_step([tx, ty, SAFE_HEIGHT], steps=60)

        if tz < SAFE_HEIGHT - 0.05:
            self._ik_step([tx, ty, tz], steps=50)
        else:
            self._ik_step([tx, ty, tz], steps=30)

    def move_to_raw(self, target, steps=60):
        self._ik_step(target, steps)


class SimulationEnvironment:

    def __init__(self, gui=True):
        self.gui = gui
        self.objects = []
        self.spawned = 0
        self.planner = None
        self.vision = VisionModule()          

    def start(self):
        p.connect(p.GUI if self.gui else p.DIRECT)
        p.setAdditionalSearchPath(pybullet_data.getDataPath())
        p.setGravity(0, 0, -9.81)

        p.loadURDF("plane.urdf")

        p.createMultiBody(
            baseMass=0,
            baseCollisionShapeIndex=p.createCollisionShape(
                p.GEOM_BOX, halfExtents=[2.5, 0.4, 0.05]
            ),
            baseVisualShapeIndex=p.createVisualShape(
                p.GEOM_BOX,
                halfExtents=[2.5, 0.4, 0.05],
                rgbaColor=[0.15, 0.15, 0.15, 1]
            ),
            basePosition=[0, CONVEYOR_Y, 0.2]
        )

        r1_id = p.loadURDF("kuka_iiwa/model.urdf", [0.2, -0.5, 0], useFixedBase=True)
        r2_id = p.loadURDF("kuka_iiwa/model.urdf", [1.35, -1.15, 0], useFixedBase=True)

        self.r1 = RobotArm(r1_id)
        self.r2 = RobotArm(r2_id)

        self.r1_home = [0.2, -0.5, SAFE_HEIGHT]
        self.r2_home = [1.35, -1.15, SAFE_HEIGHT]

        cx, cy = 1.35, -1.15
        r = 0.85

        self.bins = {
            "red":   [cx + r * math.cos(math.radians(120)),
                      cy + r * math.sin(math.radians(120)), 0.25],
            "blue":  [cx + r * math.cos(math.radians(165)),
                      cy + r * math.sin(math.radians(165)), 0.25],
            "green": [cx + r * math.cos(math.radians(210)),
                      cy + r * math.sin(math.radians(210)), 0.25],
        }

        for color, pos in self.bins.items():
            self._create_bin(pos, color)

        self.vision.open_window()                

        print("Environment Ready ✓")

    def _create_bin(self, position, color):
        x, y, z = position
        z -= 0.25

        size = 0.23
        height = 0.30
        wall = 0.025

        rgba = [c * 0.6 for c in COLORS[color][:3]] + [0.25]

        # base
        p.createMultiBody(
            baseMass=0,
            baseCollisionShapeIndex=p.createCollisionShape(
                p.GEOM_BOX, halfExtents=[size, size, wall]
            ),
            baseVisualShapeIndex=p.createVisualShape(
                p.GEOM_BOX,
                halfExtents=[size, size, wall],
                rgbaColor=[c * 0.8 for c in rgba[:3]] + [0.4]
            ),
            basePosition=[x, y, z]
        )

        # 4 walls
        for dx, dy in [(size, 0), (-size, 0), (0, size), (0, -size)]:
            p.createMultiBody(
                baseMass=0,
                baseCollisionShapeIndex=p.createCollisionShape(
                    p.GEOM_BOX,
                    halfExtents=[
                        wall if dx else size,
                        wall if dy else size,
                        height
                    ]
                ),
                baseVisualShapeIndex=p.createVisualShape(
                    p.GEOM_BOX,
                    halfExtents=[
                        wall if dx else size,
                        wall if dy else size,
                        height
                    ],
                    rgbaColor=rgba
                ),
                basePosition=[x + dx, y + dy, z + height]
            )

    def can_spawn(self):
        if self.planner:
            if self.spawned >= self.planner.total_objects:
                return False
        else:
            if self.spawned >= TOTAL_OBJECTS:
                return False

        for obj in self.objects:
            pos, _ = p.getBasePositionAndOrientation(obj["id"])
            if abs(pos[0] - SPAWN_X) < SPAWN_GAP:
                return False

        return True

    def spawn(self):
        shape = random.choices(
            ["sphere", "cube", "cylinder"],
            weights=[1, 1, 1]
        )[0]

        color = random.choices(
            ["red", "green", "blue"],
            weights=[1, 1, 1]
        )[0]

        size = 0.08

        if shape == "sphere":
            col = p.createCollisionShape(p.GEOM_SPHERE, radius=size)
            vis = p.createVisualShape(p.GEOM_SPHERE, radius=size, rgbaColor=COLORS[color])

        elif shape == "cube":
            col = p.createCollisionShape(p.GEOM_BOX, halfExtents=[size]*3)
            vis = p.createVisualShape(p.GEOM_BOX, halfExtents=[size]*3, rgbaColor=COLORS[color])

        else:
            col = p.createCollisionShape(p.GEOM_CYLINDER, radius=size, height=size*2)
            vis = p.createVisualShape(p.GEOM_CYLINDER, radius=size, length=size*2, rgbaColor=COLORS[color])

        body = p.createMultiBody(
            baseMass=0.2,
            baseCollisionShapeIndex=col,
            baseVisualShapeIndex=vis,
            basePosition=[SPAWN_X, CONVEYOR_Y, 0.27]
        )

        self.objects.append({"id": body, "shape": shape, "color": color, "done": False})
        self.spawned += 1

    def step(self):
        if self.can_spawn():
            self.spawn()

        for obj in self.objects:
            if obj["done"]:
                continue

            pos, _ = p.getBasePositionAndOrientation(obj["id"])

            if pos[0] < 2.2:
                p.resetBaseVelocity(obj["id"], [BELT_SPEED, 0, 0])

            if abs(pos[0] - PICK_ZONE_X) < 0.1:

                if self.planner and not self.planner.should_pick(obj):
                    continue

                p.resetBaseVelocity(obj["id"], [0, 0, 0])

                # ← mark correct pick in vision
                self.vision.mark_picked(obj["id"])

                self.r1.move_to([pos[0], pos[1], SAFE_HEIGHT])
                self.r1._ik_step([pos[0], pos[1], pos[2] + 0.05], steps=50)

                c1 = p.createConstraint(
                    self.r1.robot_id, 6, obj["id"], -1,
                    p.JOINT_FIXED, [0, 0, 0], [0, 0, 0], [0, 0, 0])

                self.r1._ik_step([pos[0], pos[1], SAFE_HEIGHT], steps=40)

                self.r1._ik_step([0.85, -0.85, SAFE_HEIGHT], steps=70)
                self.r2.move_to([0.90, -0.90, SAFE_HEIGHT])

                c2 = p.createConstraint(
                    self.r2.robot_id, 6, obj["id"], -1,
                    p.JOINT_FIXED, [0, 0, 0], [0, 0, 0], [0, 0, 0])

                p.removeConstraint(c1)
                self.r1.move_to_raw(self.r1_home, steps=50)

                target_color = self.planner.get_target_bin(obj) if self.planner else obj["color"]
                bx, by, _ = self.bins[target_color]

                self.r2._ik_step([bx, by, SAFE_HEIGHT], steps=90)

                for _ in range(80):
                    p.stepSimulation()
                    time.sleep(1 / 300)

                self.r2._ik_step([bx, by, 0.52], steps=70)

                for _ in range(100):
                    p.stepSimulation()
                    time.sleep(1 / 300)

                self.r2._ik_step([bx, by, 0.58], steps=30)

                for _ in range(40):
                    p.stepSimulation()
                    time.sleep(1 / 300)

                p.resetBaseVelocity(obj["id"], [0, 0, 0])
                p.removeConstraint(c2)

                # ← clear tick once Robot 2 releases
                self.vision.mark_released(obj["id"])

                self.r2._ik_step([bx, by, SAFE_HEIGHT], steps=40)
                self.r2.move_to_raw(self.r2_home, steps=60)

                obj["done"] = True
                break

        # ← update vision every step (time-gated inside vision module)
        self.vision.update(self.objects, self.planner)

        p.stepSimulation()

    def stop(self):
        self.vision.close_window()            
        p.disconnect()