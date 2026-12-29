# 블렌더 공통 도구. 단위: 1 = 10mm
import bpy,bmesh,math,os,json
from mathutils import Vector,Matrix
S=.1;R=math.radians;VT=os.environ.get('VERT');VW,VH=(1080,1920) if VT else (1920,1080);PF='v_' if VT else ''
FT=os.path.expanduser('~/AppData/Local/Microsoft/Windows/Fonts/')
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def link(o):bpy.context.scene.collection.objects.link(o);return o
def obj(n,bm,m=None):
    me=bpy.data.meshes.new(n);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(me);bm.free();o=link(bpy.data.objects.new(n,me))
    if m:me.materials.append(m)
    return o
def mat(n,c,met=1,ro=.3,bump=0,bs=60,coat=0,aniso=0):
    m=bpy.data.materials.new(n);m.use_nodes=True;t=m.node_tree;b=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value=(*c,1);b.inputs['Metallic'].default_value=met;b.inputs['Roughness'].default_value=ro;b.inputs['Coat Weight'].default_value=coat;b.inputs['Anisotropic'].default_value=aniso
    if bump:
        co=t.nodes.new('ShaderNodeTexCoord');nz=t.nodes.new('ShaderNodeTexNoise');nz.inputs['Scale'].default_value=bs;nz.inputs['Detail'].default_value=3
        bp=t.nodes.new('ShaderNodeBump');bp.inputs['Strength'].default_value=bump;bp.inputs['Distance'].default_value=.004
        t.links.new(co.outputs['Object'],nz.inputs['Vector']);t.links.new(nz.outputs['Fac'],bp.inputs['Height']);t.links.new(bp.outputs['Normal'],b.inputs['Normal'])
    return m
def mats():
    return dict(al=mat('al',(.86,.865,.87),1,.36,.12,70),pol=mat('pol',(.83,.83,.84),1,.12),st=mat('st',(.62,.61,.59),1,.16),hard=mat('hard',(.50,.49,.47),1,.22),blk=mat('blk',(.018,.018,.02),0,.38),
      cop=mat('cop',(.72,.36,.2),1,.33),pad=mat('pad',(.10,.085,.075),.35,.7,.8,40),pew=mat('pew',(.36,.38,.41),1,.25),red=mat('red',(.62,.018,.025),.55,.24,coat=.4),
      sal=mat('sal',(.60,.13,.075),0,.55,.3,40),rub=mat('rub',(.016,.016,.017),0,.62,.5,30),tan=mat('tan',(.42,.19,.055),0,.6,.4,25),cham=mat('cham',(.76,.63,.42),1,.33),
      nyl=mat('nyl',(.82,.82,.8),0,.35),rot=mat('rot',(.55,.55,.55),1,.28,aniso=.5),rim=mat('rim',(.6,.6,.61),1,.27),brs=mat('brs',(.70,.47,.17),1,.22))
def poly(n,pts,y0,y1,m=None,bev=0,seg=3,axis='Y'):
    bm=bmesh.new();v=[bm.verts.new((x*S,y0*S,z*S)) for x,z in pts];f=bm.faces.new(v);r=bmesh.ops.extrude_face_region(bm,geom=[f]);bmesh.ops.translate(bm,vec=(0,(y1-y0)*S,0),verts=[q for q in r['geom'] if isinstance(q,bmesh.types.BMVert)])
    o=obj(n,bm,m)
    if bev:bevel(o,bev,seg)
    return o
def slab(o,no,red,whole=False,at=0):
    """평면으로 잘라 no 방향을 버리고 단면을 붉게 채운다"""
    apply(o);bm=bmesh.new();bm.from_mesh(o.data);o.data.materials.append(red);k=len(o.data.materials)-1
    if whole:G=[list(bm.verts)]
    else:
        G=[];seen=set()
        for v in bm.verts:
            if v in seen:continue
            st=[v];seen.add(v);g=[]
            while st:
                q=st.pop();g.append(q)
                for e in q.link_edges:
                    w=e.other_vert(q)
                    if w not in seen:seen.add(w);st.append(w)
            G.append(g)
    G=[(g,{e for v in g for e in v.link_edges},{f for v in g for f in v.link_faces}) for g in G]
    for v,e,f in G:
        r=bmesh.ops.bisect_plane(bm,geom=list(v)+list(e)+list(f),plane_co=[at*S*q for q in no],plane_no=no,clear_outer=True,dist=1e-6)
        ed=[x for x in r['geom_cut'] if isinstance(x,bmesh.types.BMEdge)]
        if ed:
            nb={}
            for x in ed:
                for q in x.verts:nb.setdefault(q,[]).append(x.other_vert(q))
            if not whole and all(len(q)==2 for q in nb.values()):
                a=ed[0].verts[0];lp=[a];pv=None;cu=a
                while True:
                    nx=nb[cu][0] if nb[cu][0] is not pv else nb[cu][1]
                    if nx is a:break
                    lp.append(nx);pv,cu=cu,nx
                if len(lp)==len(nb):
                    x=bm.faces.new(lp);x.material_index=k;x.smooth=False;continue
            t=bmesh.ops.triangle_fill(bm,use_beauty=True,use_dissolve=False,edges=ed,normal=no)
            for x in t['geom']:
                if isinstance(x,bmesh.types.BMFace):x.material_index=k;x.smooth=False
    if o.data.has_custom_normals:
        bm.to_mesh(o.data);bm.free()
        with bpy.context.temp_override(object=o,active_object=o,selected_objects=[o]):bpy.ops.mesh.customdata_custom_splitnormals_clear()
    else:bm.to_mesh(o.data);bm.free()
    return smooth(o,28)
def engrave(o,T):
    for t in T:boo(o,t)
    me=o.data
    if me.has_custom_normals:
        with bpy.context.temp_override(object=o,active_object=o,selected_objects=[o]):bpy.ops.mesh.customdata_custom_splitnormals_clear()
    smooth(o,20);w2=o.modifiers.new('wn','WEIGHTED_NORMAL');w2.keep_sharp=True;return apply(o)
def bevel(o,w,seg=3,ang=30):
    b=o.modifiers.new('bev','BEVEL');b.width=w*S;b.segments=seg;b.limit_method='ANGLE';b.angle_limit=R(ang);b.harden_normals=False;return o
def smooth(o,ang=35):
    for p in o.data.polygons:p.use_smooth=True
    with bpy.context.temp_override(object=o,active_object=o,selected_objects=[o],selected_editable_objects=[o]):bpy.ops.object.shade_smooth_by_angle(angle=R(ang))
    return o
def lathe(n,prof,m=None,seg=96,axis='Y',ang=35):
    """prof: (r,y) 목록. Y축 회전체. r=0에서 닫힘"""
    bm=bmesh.new();rs=[]
    for r,y in prof:
        if r<1e-6:rs.append([bm.verts.new((0,y*S,0))])
        else:rs.append([bm.verts.new((r*S*math.cos(2*math.pi*i/seg),y*S,r*S*math.sin(2*math.pi*i/seg))) for i in range(seg)])
    closed=prof[0][0]>1e-6
    P=list(zip(rs,rs[1:]))+([(rs[-1],rs[0])] if closed else [])
    for a,b in P:
        for i in range(seg):
            j=(i+1)%seg
            if len(a)==1 and len(b)==1:continue
            if len(a)==1:bm.faces.new((a[0],b[i],b[j]))
            elif len(b)==1:bm.faces.new((a[i],a[j],b[0]))
            else:bm.faces.new((a[i],a[j],b[j],b[i]))
    return smooth(obj(n,bm,m),ang)
def cyl(n,r,y0,y1,m=None,c=.4,seg=96,ri=0):
    """모서리를 딴 원기둥, ri가 있으면 관"""
    if ri:return lathe(n,[(ri,y0+c),(ri+c,y0),(r-c,y0),(r,y0+c),(r,y1-c),(r-c,y1),(ri+c,y1),(ri,y1-c)],m,seg)
    return lathe(n,[(0,y0),(r-c,y0),(r,y0+c),(r,y1-c),(r-c,y1),(0,y1)],m,seg)
def sph(n,r,p,m):
    bm=bmesh.new();bmesh.ops.create_uvsphere(bm,u_segments=48,v_segments=24,radius=r*S);o=obj(n,bm,m);o.location=Vector(p)*S;return smooth(o,180)
def box(n,c,s,m=None,bev=0):
    bm=bmesh.new();bmesh.ops.create_cube(bm,size=1);bmesh.ops.scale(bm,vec=[q*S for q in s],verts=bm.verts);bmesh.ops.translate(bm,vec=[q*S for q in c],verts=bm.verts);o=obj(n,bm,m)
    return bevel(o,bev) if bev else o
def boo(o,cut,op='DIFFERENCE',keep=False):
    apply(o);apply(cut);b=o.modifiers.new('b','BOOLEAN');b.object=cut;b.operation=op;b.solver='EXACT';apply(o)
    if not keep:bpy.data.objects.remove(cut)
    return o
def apply(o):
    bpy.context.view_layer.update();d=bpy.context.evaluated_depsgraph_get();me=bpy.data.meshes.new_from_object(o.evaluated_get(d));me.transform(o.matrix_world) if o.parent is None else None
    o.modifiers.clear();o.data=me
    if o.parent is None:o.matrix_world=Matrix()
    return o
def fin(o,w=.5,seg=3,ang=30):
    """불리언 뒤 모서리를 둥글리고 매끈하게"""
    bm=bmesh.new();bm.from_mesh(o.data);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=.0004);bmesh.ops.dissolve_limit(bm,angle_limit=R(1),verts=bm.verts,edges=bm.edges);bm.to_mesh(o.data);bm.free()
    bevel(o,w,seg,ang);o.modifiers['bev'].use_clamp_overlap=True;apply(o);smooth(o,24)
    w2=o.modifiers.new('wn','WEIGHTED_NORMAL');w2.keep_sharp=True;return apply(o)
def thread(n,r,pitch,y0,y1,m,dep=None,seg=40):
    """실제 나사산(나선)"""
    dep=dep or pitch*.55;bm=bmesh.new();N=int((y1-y0)/pitch*seg);rows=[]
    pr=[(0,r-dep),(.4,r),(.55,r),(.95,r-dep)]
    for i in range(N+1):
        a=2*math.pi*i/seg;y=y0+pitch*i/seg;rows.append([bm.verts.new((q*S*math.cos(a),min(y+t*pitch,y1+pitch)*S,q*S*math.sin(a))) for t,q in pr])
    for a,b in zip(rows,rows[1:]):
        for k in range(3):bm.faces.new((a[k],a[k+1],b[k+1],b[k]))
    o=smooth(obj(n,bm,m),50);c=cyl(n+'c',r-dep+.02,y0,y1+pitch,m,.2);return join(n,[o,c])
def tomesh(o):
    if o.type!='CURVE':return apply(o)
    bpy.context.view_layer.update();me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));me.transform(o.matrix_world);bpy.data.objects.remove(o);return link(bpy.data.objects.new('m',me))
def join(n,L):
    L=[tomesh(o) for o in L]
    a=L[0]
    with bpy.context.temp_override(object=a,active_object=a,selected_objects=L,selected_editable_objects=L):bpy.ops.object.join()
    a.name=n;return a
def hexs(r,y0,y1):return poly('hx',[(r*math.cos(R(60*i)),r*math.sin(R(60*i))) for i in range(6)],y0,y1)
def bolt(n,hr,hh,sr,L,m,y=0,hexr=None,button=False,pitch=.8):
    """머리 바닥이 y, 머리는 -y쪽, 나사는 +y쪽"""
    p=[(0,y-hh),(hr*.62,y-hh),(hr*.88,y-hh*.55),(hr,y-.25),(hr-.1,y),(0,y)] if button else [(0,y-hh),(hr-.4,y-hh),(hr,y-hh+.4),(hr,y-.2),(hr-.2,y),(0,y)]
    h=lathe(n,p,m);boo(h,hexs(hexr or hr*.5,y-hh-1,y-hh*.35));smooth(h,30);return join(n,[h,thread(n+'t',sr,pitch,y,y+L,m)])
def text(s,size,loc,rot,dep):
    c=bpy.data.curves.new('t','FONT');c.body=s;c.size=size*S;c.extrude=dep*S;c.align_x='CENTER';c.align_y='CENTER';c.font=bpy.data.fonts.load(FT+'SCDream8.otf',check_existing=True);c.resolution_u=4
    o=link(bpy.data.objects.new('t',c));o.location=Vector(loc)*S;o.rotation_euler=[R(q) for q in rot];bpy.context.view_layer.update()
    me=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()));me.transform(o.matrix_world);bpy.data.objects.remove(o);return link(bpy.data.objects.new('txt',me))
def tube(n,pts,r,m,res=12,cyc=False):
    c=bpy.data.curves.new(n,'CURVE');c.dimensions='3D';c.bevel_depth=r*S;c.bevel_resolution=res;c.use_fill_caps=True;s=c.splines.new('BEZIER');s.bezier_points.add(len(pts)-1)
    for b,p in zip(s.bezier_points,pts):b.co=Vector(p)*S;b.handle_left_type=b.handle_right_type='AUTO'
    c.resolution_u=24;c.materials.append(m);return link(bpy.data.objects.new(n,c))
def grp(n,L):
    e=link(bpy.data.objects.new(n,None))
    for o in L:o.parent=e
    return e
def key(o,p,f,v,ip='BEZIER'):
    setattr(o,p,v);o.keyframe_insert(p,frame=f)
def area(n,loc,size,pw,tgt=(0,0,0),col=(1,1,1),sy=None):
    l=bpy.data.lights.new(n,'AREA');l.energy=pw;l.size=size;l.color=col
    if sy:l.shape='RECTANGLE';l.size_y=sy
    o=link(bpy.data.objects.new(n,l));o.visible_camera=False;o.location=loc;o.rotation_euler=(Vector(tgt)-Vector(loc)).to_track_quat('-Z','Y').to_euler();return o
def studio(z=None,tgt=(0,0,0),k=1):
    """어두운 촬영대와 소프트박스"""
    w=bpy.data.worlds.new('w');bpy.context.scene.world=w;w.use_nodes=True;bg=w.node_tree.nodes['Background'];bg.inputs[0].default_value=(.05,.052,.056,1);bg.inputs[1].default_value=1.0
    area('key',(-9,-10,13),9,1500*k,tgt,(1,.965,.92));area('fill',(12,-9,5),7,420*k,tgt,(.9,.95,1));area('rim',(5,13,9),6,1300*k,tgt,(1,1,1));area('strip',(-13,3,3),1.6,520*k,tgt,(1,1,1),12);area('top',(0,0,15),7,520*k,tgt);area('front',(-5,-26,9),13,1700*k,tgt,(1,.985,.96))
    fm=mat('floor',(.052,.053,.056),0,.5)
    bm=bmesh.new();P=[(-70 if VT else -14,0),(8,0)]+[(8+7*math.sin(R(a)),7-7*math.cos(R(a))) for a in range(6,91,6)]+[(15,160 if VT else 40)]
    a=[bm.verts.new((-220,y,q)) for y,q in P];b=[bm.verts.new((220,y,q)) for y,q in P]
    for i in range(len(P)-1):bm.faces.new((a[i],b[i],b[i+1],a[i+1]))
    f=smooth(obj('floor',bm,fm),180);f.location.z=z if z is not None else -4;return f
def cam(loc,tgt,lens=85,fs=None,focus=None):
    c=bpy.data.cameras.new('cam');c.lens=lens;o=link(bpy.data.objects.new('cam',c));t=link(bpy.data.objects.new('tgt',None));t.location=tgt;o.location=loc;k=o.constraints.new('TRACK_TO');k.target=t;k.track_axis='TRACK_NEGATIVE_Z';k.up_axis='UP_Y'
    if fs:c.dof.use_dof=True;c.dof.aperture_fstop=fs;c.dof.focus_object=focus or t
    bpy.context.scene.camera=o;return o,t
def setup(spp=96,res=1):
    s=bpy.context.scene;s.render.engine='CYCLES';p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.get_devices()
    for d in p.devices:d.use=d.type=='OPTIX'
    s.cycles.device='GPU';s.cycles.samples=spp;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.02;s.cycles.use_denoising=True;s.cycles.denoiser='OPTIX';s.cycles.max_bounces=8;s.cycles.glossy_bounces=5
    s.render.use_persistent_data=True;s.render.resolution_x=VW;s.render.resolution_y=VH;s.render.resolution_percentage=int(100*res);s.render.fps=24;s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.35
    s.render.image_settings.file_format='JPEG';s.render.image_settings.quality=96

def tint(o,keys):
    """재질을 복사해 색을 키프레임. keys: [(f,rgb|None,metal,rough)] None은 원래 색"""
    good=[q.material for q in o.material_slots if q.material]
    for sl in o.material_slots:
        if sl.material is None:sl.material=good[0]
        m=sl.material.copy();sl.material=m;b=next(x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED')
        c0=tuple(b.inputs['Base Color'].default_value);m0=b.inputs['Metallic'].default_value;r0=b.inputs['Roughness'].default_value
        for f,c,me,ro in keys:
            for k,v in (('Base Color',c0 if c is None else (*c,1)),('Metallic',m0 if c is None else me),('Roughness',r0 if c is None else ro)):
                b.inputs[k].default_value=v;b.inputs[k].keyframe_insert('default_value',frame=f)
RUBY=((.55,.012,.022),.6,.25);DIM=((.055,.057,.062),.4,.5)
def track(name,pts,f0,f1):
    """3D 점을 화면 좌표로. pts: {이름: (물체 또는 None,(x,y,z)mm)}"""
    from bpy_extras.object_utils import world_to_camera_view as W
    s=bpy.context.scene;out=[]
    for f in range(f0,f1+1):
        s.frame_set(f);bpy.context.view_layer.update();d={}
        for k,(o,p) in pts.items():
            v=Vector(p)*S;v=o.matrix_world@v if o else v;q=W(s,s.camera,v);d[k]=[round(q.x*VW,1),round((1-q.y)*VH,1)]
        out.append(d)
    json.dump(out,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','work',PF+name+'.json'),'w'))
def go(name,N,argv,stills):
    """인자: still=시험 화면, 그 밖=전체"""
    s=bpy.context.scene;s.frame_start=0;s.frame_end=N-1
    if VT:  # 세로: 같은 카메라에서 렌즈만 넓히고 부품을 화면 위쪽으로 올린다
        k,sh=dict(K1=(.58,.08),K2=(.6,.08),K3=(.66,.08),K4=(.72,.08),G1=(.68,.08),C1=(.75,.08),M1=(.8,.08),M2=(.64,.08),M3=(.62,.08))[name];s.camera.data.lens*=k;s.camera.data.shift_y=-sh;s.cycles.samples=48
        a=[q for q in argv if q.startswith('n=')];s.frame_end=min(N-1,int(a[0][2:])) if a else N-1
    w=os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','work'))
    if 'track' in argv:return
    if 'still' in argv:
        s.render.resolution_percentage=100 if 'full' in argv else 50;s.cycles.samples=32
        for f in stills:s.frame_set(f);s.render.filepath=f'{w}/{PF}t_{name}_{f:03d}.jpg';bpy.ops.render.render(write_still=True)
    else:
        os.makedirs(f'{w}/{PF}r_{name}',exist_ok=True);s.render.filepath=f'{w}/{PF}r_{name}/';bpy.ops.render.render(animation=True)
