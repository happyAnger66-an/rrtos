"""Apply to an isolated checkout of DOMINO 9c94f2d. No change to predict_action or scoring."""
from pathlib import Path


def replace(path, src, dst):
    f = Path(path)
    data = f.read_text()
    if dst in data:
        return
    assert data.count(src) == 1, path
    f.write_text(data.replace(src,dst))


# RGB-only cases never call point-cloud export.
cam = Path("DOMINO/envs/camera/camera.py")
assert "o3d." not in cam.read_text()
cam.write_text(cam.read_text().replace("import open3d as o3d\n", ""))
save = Path("DOMINO/envs/utils/save_file.py")
if "\nimport open3d as o3d\n" in save.read_text():
    save.write_text(save.read_text().replace("\nimport open3d as o3d\n", "\n"))
replace(save, "def save_pcd(save_path, pcd_arr, color=False):\n",
        "def save_pcd(save_path, pcd_arr, color=False):\n    import open3d as o3d\n")

# Only skip the non-module, training-target mask builders. Keep DINO, world queries,
# the action head, all state_dict keys, and the original strict=True load.
path = Path("DOMINO/policy/PUMA/PUMA/model/modules/grounding_sam/world_feature.py")
marker = "        self.image_grounder = GroundedSAM2ImageGrounder("
replace(path, marker, '''        if __import__("os").environ.get("P04_PREDICT_ONLY") == "1":
            self.image_grounder = self.video_grounder = None
            return
''' + marker)
