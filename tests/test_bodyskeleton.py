# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
"""The Body sliders 3D preview follows the loaded model's own skeleton (ui/body3d.js bodyPose parentOf):
- on the game's skeleton, where SKEL_Spine_Root and SKEL_Pelvis are siblings under SKEL_ROOT and the neck and
  clavicles hang off the top spine bone, a hip or butt slider grows the hips and thighs only: the upper body, head and
  hands stay their size (before, the spine was scaled as if it hung off the pelvis, so the upper body shrank);
- every region reaches the same world girth on that skeleton as on the assumed one, so the shape is the same body;
- the head, hands and feet stay their own size whatever the sliders do;
- ui/app.js passes the loaded model's parents (b3dParents) on every call of the shape.
No DOM, no WebGL: body3d.js is pure maths, imported in Node; the wiring is checked against the source."""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'ui'
NODE = shutil.which('node')
APP = (UI / 'app.js').read_text('utf-8')
URL = json.dumps((UI / 'body3d.js').as_uri())

# the game's skeleton, as tests/test_wardrobe3d_idle.py builds it: the spine and the pelvis both hang from SKEL_ROOT,
# with unmapped spine and neck bones in between
GAME = {'SKEL_ROOT': None, 'SKEL_Pelvis': 'SKEL_ROOT', 'SKEL_Spine_Root': 'SKEL_ROOT'}
_prev = 'SKEL_Spine_Root'
for _n in ('SKEL_Spine0', 'SKEL_Spine1', 'SKEL_Spine2', 'SKEL_Spine3'):
    GAME[_n], _prev = _prev, _n
GAME.update({'SKEL_Neck0': 'SKEL_Spine3', 'SKEL_Neck1': 'SKEL_Neck0', 'SKEL_Head': 'SKEL_Neck1'})
for _s in ('L', 'R'):
    GAME.update({f'SKEL_{_s}_Clavicle': 'SKEL_Spine3', f'SKEL_{_s}_UpperArm': f'SKEL_{_s}_Clavicle',
                 f'SKEL_{_s}_Forearm': f'SKEL_{_s}_UpperArm', f'SKEL_{_s}_Hand': f'SKEL_{_s}_Forearm',
                 f'SKEL_{_s}_Thigh': 'SKEL_Pelvis', f'SKEL_{_s}_Calf': f'SKEL_{_s}_Thigh', f'SKEL_{_s}_Foot': f'SKEL_{_s}_Calf'})

EVERY = {'Weight: hip': 1.0, 'Butt: shape': 1.0, 'Weight: belly': -0.6, 'Weight: obliques': 0.4, 'Chest: volume': 0.8,
         'Weight: chest': -0.3, 'Muscle: back': 0.6, 'Weight: neck': 0.5, 'Muscle: shoulder': 1.0,
         'Muscle: biceps': 0.8, 'Weight: forearm': -1.0, 'Weight: thigh': 0.7, 'Thigh: upper width': 1.0,
         'Weight: calf': -0.5}


def worlds(regions, skeleton):
    """each bone's world girth on a skeleton ({bone: parent}) for a slider set; with skeleton None, bodyPose's own
    assumed parents (no parentOf), measured down ASSUMED_PARENT"""
    return node('''
const M = await import(%s);
const sk = %s;
const parentOf = sk ? (n => sk[n] || null) : undefined;
const up = sk ? parentOf : (n => M.ASSUMED_PARENT[n] || null);
const pose = M.bodyPose(%s, parentOf).bones;
const names = new Set([...Object.keys(sk || {}), ...Object.keys(M.ASSUMED_PARENT), 'SKEL_Pelvis']);
const out = {};
for (const n of names) { let w = 1; for (let b = n, k = 0; b && k < 64; b = up(b), k++) if (pose[b]) w *= pose[b].s[0]; out[n] = w; }
console.log(JSON.stringify(out));
''' % (URL, json.dumps(skeleton), json.dumps(regions)))


def node(script):
    r = subprocess.run([NODE, '--input-type=module', '-e', script], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return json.loads(r.stdout.strip().splitlines()[-1])


@unittest.skipUnless(NODE, 'Node.js is not installed')
class GameSkeleton(unittest.TestCase):
    UPPER = ('SKEL_Spine_Root', 'SKEL_Spine2', 'SKEL_Spine3', 'SKEL_Neck0', 'SKEL_Head',
             'SKEL_L_Clavicle', 'SKEL_L_UpperArm', 'SKEL_L_Hand', 'SKEL_R_Hand')

    def test_hips_and_butt_leave_the_upper_body_alone(self):
        for s in ('Weight: hip', 'Butt: shape', 'Muscle: hip', 'Weight: butt', 'Muscle: butt'):
            w = worlds({s: 1.0}, GAME)
            self.assertGreater(w['SKEL_Pelvis'], 1.0, '%s fills the hips' % s)
            for b in self.UPPER:
                self.assertAlmostEqual(w[b], 1.0, places=6, msg='%s leaves %s its size' % (s, b))

    def test_slim_hips_do_not_grow_the_upper_body(self):
        w = worlds({'Weight: hip': -1.0}, GAME)
        self.assertLess(w['SKEL_Pelvis'], 1.0)
        for b in self.UPPER:
            self.assertAlmostEqual(w[b], 1.0, places=6, msg='slim hips leave %s its size' % b)

    def test_same_body_on_either_skeleton(self):
        game, assumed = worlds(EVERY, GAME), worlds(EVERY, None)
        for b in ('SKEL_Pelvis', 'SKEL_Spine_Root', 'SKEL_Spine1', 'SKEL_Spine2', 'SKEL_Neck0', 'SKEL_Head',
                  'SKEL_L_Clavicle', 'SKEL_R_UpperArm', 'SKEL_L_Forearm', 'SKEL_R_Hand',
                  'SKEL_L_Thigh', 'SKEL_R_Calf', 'SKEL_L_Foot'):
            self.assertAlmostEqual(game[b], assumed[b], places=2, msg='%s: same girth on the game skeleton' % b)

    def test_head_hands_and_feet_keep_their_size(self):
        w = worlds(EVERY, GAME)
        for b in ('SKEL_Head', 'SKEL_L_Hand', 'SKEL_R_Hand', 'SKEL_L_Foot', 'SKEL_R_Foot'):
            self.assertAlmostEqual(w[b], 1.0, places=2, msg='%s keeps its own size' % b)

    def test_untouched_is_still_rest(self):
        self.assertEqual(node('''
const M = await import(%s);
console.log(JSON.stringify(Object.keys(M.bodyPose({}, n => (%s)[n] || null).bones)));
''' % (URL, json.dumps(GAME))), [], 'no slider touched: no bone moves')


class Wiring(unittest.TestCase):
    def test_every_shape_gets_the_models_parents(self):
        calls = re.findall(r'B3_POSE\(b3dRegions\([^)]*\)[^;]*', APP)
        self.assertGreaterEqual(len(calls), 3, 'the load, the live re-shape and the drag all shape the body')
        for c in calls:
            self.assertIn('b3dParents()', c, 'bodyPose gets the loaded skeleton: %s' % c)

    def test_parents_come_from_the_loaded_bones(self):
        m = re.search(r'function b3dParents\(\) \{(.*?)\n  \}', APP, re.S)
        self.assertIsNotNone(m)
        self.assertIn('B3.viewer?.base?.bones', m.group(1))
        self.assertIn('isBone', m.group(1), 'stops at the top of the skeleton, not the model group')


if __name__ == '__main__':
    unittest.main()
