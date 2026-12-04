# rider.glb 읽기 (정점 순서 그대로): 월드 좌표 위치 · 법선 · 인덱스 · 머리뼈 가중치
import json, struct, numpy as np
CT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
def load(path):
    b = open(path, 'rb').read()
    l = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + l])
    o = 20 + l; bl = struct.unpack('<I', b[o:o + 4])[0]; binc = b[o + 8:o + 8 + bl]
    return j, binc
def acc(j, binc, i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    dt = CT[a['componentType']]; n = NC[a['type']]; off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    stride = bv.get('byteStride', 0); isz = np.dtype(dt).itemsize * n
    if stride and stride != isz:
        raw = np.frombuffer(binc, np.uint8, count=stride * a['count'], offset=off).reshape(a['count'], stride)[:, :isz]
        return np.frombuffer(raw.tobytes(), dt).reshape(a['count'], n)
    return np.frombuffer(binc, dt, count=a['count'] * n, offset=off).reshape(a['count'], n)
def node_world(j):
    import numpy as np
    def local(nd):
        if 'matrix' in nd: return np.array(nd['matrix']).reshape(4, 4).T
        T = np.eye(4); t = nd.get('translation', [0, 0, 0]); r = nd.get('rotation', [0, 0, 0, 1]); s = nd.get('scale', [1, 1, 1])
        x, y, z, w = r
        R = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
        T[:3, :3] = R * np.array(s)[None, :]; T[:3, 3] = t; return T
    parent = {}
    for i, nd in enumerate(j['nodes']):
        for c in nd.get('children', []): parent[c] = i
    W = {}
    def world(i):
        if i in W: return W[i]
        M = local(j['nodes'][i]); W[i] = (world(parent[i]) @ M) if i in parent else M; return W[i]
    for i in range(len(j['nodes'])): world(i)
    return W
def rider(path):
    j, binc = load(path)
    W = node_world(j)
    mi = next(i for i, nd in enumerate(j['nodes']) if 'mesh' in nd)
    prim = j['meshes'][j['nodes'][mi]['mesh']]['primitives'][0]
    P = acc(j, binc, prim['attributes']['POSITION']).astype(float)
    N = acc(j, binc, prim['attributes']['NORMAL']).astype(float)
    I = acc(j, binc, prim['indices']).astype(np.int64).reshape(-1, 3)
    J = acc(j, binc, prim['attributes']['JOINTS_0']); Wt = acc(j, binc, prim['attributes']['WEIGHTS_0']).astype(float)
    if Wt.dtype != float or Wt.max() > 1.5: Wt = Wt / Wt.max()
    M = W[mi]
    Pw = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3]; Nw = N @ M[:3, :3].T; Nw /= np.linalg.norm(Nw, axis=1, keepdims=True)
    skin = j['skins'][j['nodes'][mi]['skin']]; joints = [j['nodes'][k]['name'] for k in skin['joints']]
    hd = joints.index('head')
    hw = (Wt * (J == hd)).sum(1)
    return j, binc, prim, Pw, Nw, I, hw
