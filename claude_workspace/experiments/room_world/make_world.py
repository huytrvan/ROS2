#!/usr/bin/env python3
"""Room description (YAML, measured sizes) -> Gazebo world (.sdf) and a 2D map for Nav2 (.pgm + .yaml).

22 Dec 2026. Low-poly on purpose: walls, tables and chairs become boxes. That is all a 2D lidar at 0.15 m and
Nav2 need, and boxes make clean, fast Gazebo collisions. A scan mesh (OBJ/DAE/STL from the iPhone app) can be
added as well, for looks or as the only geometry.

Usage: python3 make_world.py ROOM.yaml [OUT_DIR]      (default OUT_DIR: next to the YAML)
       python3 make_world.py MAP.yaml [OUT_DIR]       a saved SLAM map (map_saver .yaml + .pgm): walls only
Writes OUT_DIR/<name>.sdf, OUT_DIR/<name>_map.pgm, OUT_DIR/<name>_map.yaml, and prints a summary.
From a map (or a ROOM.yaml with `map: MAP.yaml` instead of `outline:`): every occupied map cell becomes wall, merged
into as few boxes as possible; small specks (people, noise) under `map_min_blob` cells are dropped. The world origin is
the map origin's (0, 0), i.e. where the lidar was when mapping started. No _map.pgm is written: the SLAM map is the map.
The robot spawns at the world origin, so the YAML's `spawn` point is moved there (everything else is shifted).
YAML format: see tutorial_room.yaml (every key is commented there).
"""
import math, os, sys
import yaml

def rect(name, cx, cy, cz, sx, sy, sz, yaw, colour):
    return dict(kind='box', name=name, c=(cx, cy, cz), s=(sx, sy, sz), yaw=yaw, colour=colour)

def read_pgm(path):
    data = open(path, 'rb').read(); fields, pos = [], 0
    while len(fields) < 4:                      # magic, width, height, maxval; skip # comments
        while data[pos:pos + 1].isspace(): pos += 1
        if data[pos:pos + 1] == b'#':
            pos = data.index(b'\n', pos) + 1; continue
        end = pos
        while not data[end:end + 1].isspace(): end += 1
        fields.append(data[pos:end]); pos = end
    if fields[0] != b'P5': sys.exit(f"{path}: only binary PGM (P5) is read, this is {fields[0].decode()}")
    W, H, mx = int(fields[1]), int(fields[2]), int(fields[3])
    if mx > 255: sys.exit(f"{path}: 16-bit PGM not supported")
    px = data[pos + 1:pos + 1 + W * H]
    return W, H, [px[j * W:(j + 1) * W] for j in range(H)]

def map_walls(map_yaml, h, min_blob, colour):
    """Occupied cells of a ROS map -> boxes (room coordinates = map frame)."""
    m = yaml.safe_load(open(map_yaml)); res = m['resolution']; ox, oy = m['origin'][0], m['origin'][1]
    if len(m['origin']) > 2 and abs(m['origin'][2]) > 1e-6: sys.exit("map origin has a yaw: not supported")
    W, H, rows = read_pgm(os.path.join(os.path.dirname(os.path.abspath(map_yaml)), m['image']))
    neg = m.get('negate', 0); th = m.get('occupied_thresh', 0.65)
    occ = [[((v / 255.0) if neg else (255 - v) / 255.0) > th for v in r] for r in rows]
    seen = [[False] * W for _ in range(H)]      # drop small 8-connected specks
    for j in range(H):
        for i in range(W):
            if occ[j][i] and not seen[j][i]:
                stack, blob = [(j, i)], []; seen[j][i] = True
                while stack:
                    y, x = stack.pop(); blob.append((y, x))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            yy, xx = y + dy, x + dx
                            if 0 <= yy < H and 0 <= xx < W and occ[yy][xx] and not seen[yy][xx]:
                                seen[yy][xx] = True; stack.append((yy, xx))
                if len(blob) < min_blob:
                    for y, x in blob: occ[y][x] = False
    boxes, open_runs = [], {}                   # runs per row, merged downwards while identical
    for j in range(H + 1):
        runs = set()
        if j < H:
            i = 0
            while i < W:
                if occ[j][i]:
                    k = i
                    while k < W and occ[j][k]: k += 1
                    runs.add((i, k)); i = k
                else: i += 1
        nxt = {}
        for r, j0 in open_runs.items():
            if r in runs: nxt[r] = j0
            else: boxes.append((r[0], r[1], j0, j))
        for r in runs:
            if r not in nxt: nxt[r] = j
        open_runs = nxt
    solids = []
    for k, (i0, i1, j0, j1) in enumerate(boxes):   # pixel rows run from the top (max y) down
        sx, sy = (i1 - i0) * res, (j1 - j0) * res
        cx = ox + (i0 + i1) / 2 * res; cy = oy + (H - (j0 + j1) / 2) * res
        solids.append(rect(f"map_wall_{k}", cx, cy, h / 2, sx, sy, h, 0.0, colour))
    return solids, sum(sum(r) for r in occ)

def build(room):
    """Return the list of solids, in room coordinates (metres, yaw in rad)."""
    t = room.get('wall_thickness', 0.1); h = room.get('wall_height', 1.2)
    wall_c = room.get('wall_colour', [0.92, 0.92, 0.88])
    solids = []
    if room.get('map'):
        mw, cells = map_walls(room['map'], h, room.get('map_min_blob', 1), wall_c); solids += mw
        print(f"map {room['map']}: {cells} occupied cells -> {len(mw)} boxes")
    pts = room.get('outline') or []; n = len(pts)
    doors = {}
    for d in room.get('doors', []) or []:
        doors.setdefault(d['wall'], []).append((d['at'], d['at'] + d['width']))
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        L = math.hypot(x1 - x0, y1 - y0); ux, uy = (x1 - x0) / L, (y1 - y0) / L; yaw = math.atan2(uy, ux)
        pieces, s = [], -t / 2                     # walls run t/2 past each corner, so corners close
        for a, b in sorted(doors.get(i, [])):
            if not (0 <= a < b <= L): sys.exit(f"door on wall {i} ({a}..{b} m) is outside the wall (0..{L:.2f} m)")
            pieces.append((s, a)); s = b
        pieces.append((s, L + t / 2))
        for k, (a, b) in enumerate(pieces):
            if b - a < 1e-3: continue
            m = (a + b) / 2
            solids.append(rect(f"wall_{i}_{k}", x0 + ux * m, y0 + uy * m, h / 2, b - a, t, h, yaw, wall_c))
    for b in room.get('boxes', []) or []:
        sx, sy, sz = b['size']; z0 = b.get('z', 0.0)
        solids.append(rect(b['name'], b['xy'][0], b['xy'][1], z0 + sz / 2, sx, sy, sz,
                           math.radians(b.get('yaw', 0)), b.get('colour', [0.6, 0.5, 0.4])))
    for tb in (room.get('tables', []) or []) + (room.get('chairs', []) or []):
        # top + 4 legs: a lidar at 0.15 m only sees the legs, the robot's tray and mast can still hit the top
        sx, sy, sz = tb['size']; top = tb.get('top', 0.03); leg = tb.get('leg', 0.05)
        inset = tb.get('inset', 0.03); yaw = math.radians(tb.get('yaw', 0)); cx, cy = tb['xy']
        col = tb.get('colour', [0.75, 0.65, 0.5])
        solids.append(rect(f"{tb['name']}_top", cx, cy, sz - top / 2, sx, sy, top, yaw, col))
        dx, dy = sx / 2 - inset - leg / 2, sy / 2 - inset - leg / 2
        for k, (px, py) in enumerate([(dx, dy), (dx, -dy), (-dx, dy), (-dx, -dy)]):
            wx = cx + px * math.cos(yaw) - py * math.sin(yaw); wy = cy + px * math.sin(yaw) + py * math.cos(yaw)
            solids.append(rect(f"{tb['name']}_leg{k}", wx, wy, (sz - top) / 2, leg, leg, sz - top, yaw, [0.3, 0.3, 0.3]))
    for c in room.get('cylinders', []) or []:
        solids.append(dict(kind='cyl', name=c['name'], c=(c['xy'][0], c['xy'][1], c['height'] / 2),
                           r=c['radius'], h=c['height'], colour=c.get('colour', [0.7, 0.7, 0.7])))
    return solids

def shift(solids, ox, oy):
    for s in solids:
        s['c'] = (s['c'][0] - ox, s['c'][1] - oy, s['c'][2])
    return solids

def material(c):
    rgb = ' '.join(f"{v:g}" for v in c[:3])
    return f"<material><ambient>{rgb} 1</ambient><diffuse>{rgb} 1</diffuse></material>"

def sdf(room, solids, ox, oy):
    name = room['name']; out = []
    for s in solids:
        if s['kind'] == 'box':
            g = f"<box><size>{s['s'][0]:.4f} {s['s'][1]:.4f} {s['s'][2]:.4f}</size></box>"; yaw = s['yaw']
        else:
            g = f"<cylinder><radius>{s['r']:.4f}</radius><length>{s['h']:.4f}</length></cylinder>"; yaw = 0
        out.append(f"""      <link name="{s['name']}">
        <pose>{s['c'][0]:.4f} {s['c'][1]:.4f} {s['c'][2]:.4f} 0 0 {yaw:.5f}</pose>
        <collision name="c"><geometry>{g}</geometry></collision>
        <visual name="v"><geometry>{g}</geometry>{material(s['colour'])}</visual>
      </link>""")
    meshes = []
    for m in room.get('meshes', []) or []:
        x, y, z, r, p, w = (m.get('pose', [0, 0, 0, 0, 0, 0]) + [0] * 6)[:6]
        if m.get('up', 'z') == 'y': r += 90     # iPhone apps export Y-up; Gazebo is Z-up
        sc = m.get('scale', 1.0); uri = m['file']
        g = f"<mesh><uri>{uri}</uri><scale>{sc} {sc} {sc}</scale></mesh>"
        col = f'\n        <collision name="c"><geometry>{g}</geometry></collision>' if m.get('collision', False) else ''
        meshes.append(f"""    <model name="{m['name']}">
      <static>true</static>
      <pose>{x - ox:.4f} {y - oy:.4f} {z:.4f} {math.radians(r):.5f} {math.radians(p):.5f} {math.radians(w):.5f}</pose>
      <link name="link">{col}
        <visual name="v"><geometry>{g}</geometry></visual>
      </link>
    </model>""")
    nl = '\n'
    return f"""<?xml version="1.0" ?>
<!-- {name}: made by claude_workspace/experiments/room_world/make_world.py from {name}.yaml. Edit the YAML, not this file.
     {room.get('source', 'Sizes: see the YAML.')}
     World origin = the robot's spawn point ({ox:g}, {oy:g}) of the YAML's room coordinates. Gazebo Harmonic. -->
<sdf version="1.10">
  <world name="{name}">
    <physics name="1ms" type="ignored">
      <max_step_size>0.001</max_step_size>
      <real_time_factor>1.0</real_time_factor>
    </physics>
    <!-- No <plugin> lines, like ed3_room.sdf: Gazebo loads its default systems, the robot xacros add Sensors and Imu. -->
    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>0.9 0.9 0.9 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.4 0.2 -0.9</direction>
    </light>
    <model name="ground_plane">
      <static>true</static>
      <link name="link">
        <collision name="c"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry>
          <surface><friction><ode><mu>0.8</mu><mu2>0.8</mu2></ode></friction></surface></collision>
        <visual name="v"><geometry><plane><normal>0 0 1</normal><size>60 60</size></plane></geometry>
          {material(room.get('floor_colour', [0.75, 0.75, 0.72]))}</visual>
      </link>
    </model>
    <model name="room">
      <static>true</static>
{nl.join(out)}
    </model>
{nl.join(meshes)}
  </world>
</sdf>
"""

def inside_poly(x, y, pts):
    c = False; n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0): c = not c
    return c

def hits(s, x, y, z):
    cx, cy, cz = s['c']
    if s['kind'] == 'cyl':
        return abs(z - cz) <= s['h'] / 2 and math.hypot(x - cx, y - cy) <= s['r']
    if abs(z - cz) > s['s'][2] / 2: return False
    c, sn = math.cos(-s['yaw']), math.sin(-s['yaw']); dx, dy = x - cx, y - cy
    return abs(dx * c - dy * sn) <= s['s'][0] / 2 and abs(dx * sn + dy * c) <= s['s'][1] / 2

def occupancy(room, solids, ox, oy, res, z):
    """What the lidar sees at height z: occupied 0, free 254, outside the room 205 (unknown)."""
    pts = [(p[0] - ox, p[1] - oy) for p in room['outline']]
    pad = room.get('wall_thickness', 0.1) + 0.3
    xmin = min(p[0] for p in pts) - pad; ymin = min(p[1] for p in pts) - pad
    W = int(math.ceil((max(p[0] for p in pts) + pad - xmin) / res)); H = int(math.ceil((max(p[1] for p in pts) + pad - ymin) / res))
    near = [s for s in solids if (abs(z - s['c'][2]) <= (s['h'] if s['kind'] == 'cyl' else s['s'][2]) / 2)]
    rows = []
    for j in range(H - 1, -1, -1):              # PGM rows go top (max y) to bottom
        y = ymin + (j + 0.5) * res; row = bytearray()
        for i in range(W):
            x = xmin + (i + 0.5) * res
            if any(hits(s, x, y, z) for s in near): row.append(0)
            elif inside_poly(x, y, pts): row.append(254)
            else: row.append(205)
        rows.append(bytes(row))
    return W, H, (xmin, ymin), rows

def main():
    if len(sys.argv) < 2: sys.exit(__doc__)
    src = sys.argv[1]; room = yaml.safe_load(open(src))
    if 'image' in room:                          # a saved ROS map, not a room description
        room = {'name': os.path.splitext(os.path.basename(src))[0] + '_world', 'map': src,
                'source': f"Walls from the SLAM map {os.path.basename(src)}."}
    elif room.get('map') and not os.path.isabs(room['map']):
        room['map'] = os.path.join(os.path.dirname(os.path.abspath(src)), room['map'])
    out_dir = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(src))
    os.makedirs(out_dir, exist_ok=True)
    name = room['name']; sx, sy = (room.get('spawn', [0, 0]) + [0, 0])[:2]
    solids = shift(build(room), sx, sy)
    with open(os.path.join(out_dir, f"{name}.sdf"), 'w') as f: f.write(sdf(room, solids, sx, sy))
    pts = room.get('outline') or []
    if not pts:
        print(f"{name}: {len(solids)} boxes, spawn ({sx:g}, {sy:g}) -> world origin (no outline: no _map.pgm written)")
        print(f"wrote {out_dir}/{name}.sdf"); return
    res = room.get('map_resolution', 0.05); z = room.get('scan_height', 0.15)
    W, H, (x0, y0), rows = occupancy(room, solids, sx, sy, res, z)
    with open(os.path.join(out_dir, f"{name}_map.pgm"), 'wb') as f:
        f.write(f"P5\n# {name}: lidar view at z = {z} m, from make_world.py\n{W} {H}\n255\n".encode()); f.write(b''.join(rows))
    with open(os.path.join(out_dir, f"{name}_map.yaml"), 'w') as f:
        f.write(f"image: {name}_map.pgm\nmode: trinary\nresolution: {res}\norigin: [{x0:.3f}, {y0:.3f}, 0.0]\n"
                f"negate: 0\noccupied_thresh: 0.65\nfree_thresh: 0.25\n")
    area = abs(sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1] for i in range(len(pts)))) / 2
    print(f"{name}: {len(solids)} boxes/cylinders, {len(room.get('meshes', []) or [])} meshes, floor {area:.1f} m^2, "
          f"spawn ({sx:g}, {sy:g}) -> world origin; map {W}x{H} cells at {res} m, lidar slice z = {z} m")
    print(f"wrote {out_dir}/{name}.sdf, {name}_map.pgm, {name}_map.yaml")

if __name__ == '__main__':
    main()
