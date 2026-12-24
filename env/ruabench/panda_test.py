"""Offline test of physics and RGB rendering without any RUABench assets."""
from isaacsim import SimulationApp

app = SimulationApp({"headless": True, "disable_viewport_updates": False, "multi_gpu": False, "active_gpu": 0,
                     "renderer": "RaytracedLighting", "width": 320, "height": 240})
try:
    import numpy as np
    from isaacsim.core.api import World
    from isaacsim.core.api.objects import DynamicCuboid, FixedCuboid
    from isaacsim.sensors.camera import Camera
    import isaacsim.core.utils.rotations as rotations
    from pxr import UsdLux
    from PIL import Image

    from pathlib import Path
    import yaml
    from isaacsim.core.prims import SingleArticulation
    from isaacsim.core.utils.stage import add_reference_to_stage
    from isaacsim.core.utils.types import ArticulationAction
    world = World(stage_units_in_meters=1.0)
    light = UsdLux.DomeLight.Define(world.stage, "/World/Dome")
    light.CreateIntensityAttr(1000)
    world.scene.add(FixedCuboid(prim_path="/World/floor", name="floor",
        position=np.array([0.,0.,-0.05]),scale=np.array([3.,3.,0.1])))
    cube = world.scene.add(DynamicCuboid(prim_path="/World/cube", name="cube",
        position=np.array([0.,0.6,0.8]),size=0.3,color=np.array([1.,0.,0.])))
    config = yaml.safe_load(Path("src/ruabench/configs/robots/models/panda.yaml").read_text())
    add_reference_to_stage(str(Path("panda/panda_instanceable.usd").resolve()), "/World/Panda")
    robot = world.scene.add(SingleArticulation(prim_path="/World/Panda",name="Panda"))
    cam = Camera(prim_path="/World/Camera", position=np.array([1.65,1.65,1.3]),
        orientation=rotations.euler_angles_to_quat(np.array([0.,21.,-135.]),degrees=True),
        resolution=(640,480))
    world.reset()
    cam.initialize()
    import omni.replicator.core as rep
    world.play()
    z0 = float(cube.get_world_pose()[0][2])
    names = config["arm_joint_names"] + config["hand_joint_names"]
    assert list(robot.dof_names) == names, robot.dof_names
    home = config["initial_joint_positions"]
    target = np.array([home[n] for n in names[:7]] + [home["panda_finger_joint.*"]]*2)
    robot.set_joint_positions(target)
    target[0] += 0.35
    for _ in range(75):
        robot.apply_action(ArticulationAction(joint_positions=target))

        world.step(render=True)
    q = robot.get_joint_positions()
    print("PANDA",names,q,flush=True)
    if abs(q[0]-target[0]) > 0.05:
        raise RuntimeError("Joint tracking failed")
    z = float(cube.get_world_pose()[0][2])
    rep.orchestrator.step(rt_subframes=3)
    print("frame shape", np.shape(cam.get_rgba()),flush=True)
    rgb = np.asarray(cam.get_rgba())[:,:,:3].copy()
    Image.fromarray(rgb).save("frame.png")
    print("PHYSICS", z0,z,"RGB",rgb.shape, rgb.std(),flush=True)
    if not (z0>0.5 and 0.12<z<0.18 and rgb.shape==(480,640,3) and rgb.std()>3):
        raise RuntimeError("Physics or camera check failed")
    print("PHYSICS_CAMERA_OK",flush=True)
except BaseException:
    import traceback
    traceback.print_exc()
    raise
finally:
    app.close()
