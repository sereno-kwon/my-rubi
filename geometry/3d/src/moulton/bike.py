# 몰튼 스페이스프레임. TSR 9 영상(moulton-tsr9)의 모델을 가져와 SST WIDE 에 맞게 고침 (드롭아웃은 build_sst.py). 비율은 정측면 사진(moulton-tsr-powder-pink.jpg)에서 읽음. 단위 mm, BB가 원점, +x 앞, +z 위, 구동계는 -y
import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from kit import *
from kit import S
import numpy as np
V=Vector
AX=V((.34,0,-.9404)).normalized()          # 조향축(아래 방향)
HT,HB=V((375,0,517)),V((461.4,0,278))      # 헤드튜브 위아래 (254mm)
STt=V((-140.5,0,427));SX=STt.normalized()  # 시트튜브 위 (BB에서 450mm)
NODE=V((183.5,0,286.5));PIV=V((-1,0,41));RA=V((-442,0,-44));FA=V((616,0,-44))
LR,LM,LF=V((559.6,0,-10)),V((588.5,0,-20)),V((612,0,-26))   # 링크: 뒤 피벗, 리바운드 스톱, 앞 피벗
FL=58                                      # 링크 가운데 y
CD=V((-SX.z,0,SX.x)).normalized()          # 콘 축(뒤쪽 방향)
if CD.x>0:CD=-CD
CO=V((-108,0,222.5))                       # 콘 큰 쪽 면 중심
APX=CO+CD*37
# ---------- 재질: 물체 속성 ruby/dim/fade 로 색과 투명도를 움직인다
def M(n,c,met=1,ro=.3,bump=0,bs=60,coat=0,flake=0):
    m=mat(n,c,met,ro,bump,bs,coat);t=m.node_tree;b=next(x for x in t.nodes if x.type=='BSDF_PRINCIPLED');N=t.nodes.new;L=t.links.new
    def at(k):
        a=N('ShaderNodeAttribute');a.attribute_type='OBJECT';a.attribute_name=k;return a.outputs['Fac']
    r,d,f=at('ruby'),at('dim'),at('fade')
    def mixc(fac,a,col):
        q=N('ShaderNodeMix');q.data_type='RGBA';L(fac,q.inputs[0]);q.inputs[7].default_value=(*col,1)
        if isinstance(a,tuple):q.inputs[6].default_value=(*a,1)
        else:L(a,q.inputs[6])
        return q.outputs[2]
    def mixf(fac,a,v):
        q=N('ShaderNodeMix');L(fac,q.inputs[0]);q.inputs[3].default_value=v
        if isinstance(a,(int,float)):q.inputs[2].default_value=a
        else:L(a,q.inputs[2])
        return q.outputs[0]
    L(mixc(d,mixc(r,c,(.50,.010,.020)),(.05,.052,.056)),b.inputs['Base Color'])
    L(mixf(d,mixf(r,met,.55),.3),b.inputs['Metallic']);L(mixf(d,mixf(r,ro,.26),.5),b.inputs['Roughness'])
    s=N('ShaderNodeMath');s.operation='SUBTRACT';s.inputs[0].default_value=1;L(f,s.inputs[1]);L(s.outputs[0],b.inputs['Alpha']);return m
def mats2():
    q=dict(paint=M('paint',(.30,.325,.30),0,.30,coat=.55),pol=M('pol',(.80,.80,.81),1,.13),al=M('al',(.72,.725,.735),1,.32,.06,70),st=M('st',(.60,.59,.575),1,.17),
      stm=M('stm',(.50,.495,.48),1,.30,.05,60),blk=M('blk',(.017,.017,.019),0,.36),rub=M('rub',(.015,.015,.016),0,.58,.35,30),grip=M('grip',(.02,.02,.021),0,.75,.6,50),
      ano=M('ano',(.02,.02,.023),.75,.34),chain=M('chain',(.30,.295,.285),1,.3),grn=M('grn',(.018,.105,.062),0,.42),reds=M('reds',(.55,.02,.02),0,.4),wht=M('wht',(.80,.80,.80),0,.4),
      cut=M('cut',(.40,.010,.018),0,.45),hole=M('hole',(.012,.012,.013),0,.6),amb=M('amb',(.75,.19,.01),0,.25,coat=1),brs=M('brs',(.42,.29,.15),1,.3),rot=M('rot',(.55,.55,.55),1,.22),blu=M('blu',(.02,.05,.28),0,.4))
    return q
# ---------- 만들기 도구
def sweep(n,pts,r,m,seg=24,ri=None,cyc=False,sub=0):
    """점을 따라가는 관. r은 숫자나 점마다의 목록, ri가 있으면 속이 빈다"""
    P=[V(p) for p in pts]
    rr=list(r) if hasattr(r,'__len__') else [r]*len(P)
    if sub:
        Q=[];R2=[]
        for i in range(len(P)-1):
            p0,p1,p2,p3=(P[max(0,min(len(P)-1,i+k))] for k in(-1,0,1,2))
            for j in range(sub):
                t=j/sub;Q.append(.5*((2*p1)+(p2-p0)*t+(2*p0-5*p1+4*p2-p3)*t*t+(3*p1-p0-3*p2+p3)*t**3));R2.append(rr[i]+(rr[i+1]-rr[i])*t)
        P=Q+[P[-1]];rr=R2+[rr[-1]]
    bm=bmesh.new();T=[(P[min(len(P)-1,i+1)]-P[max(0,i-1)]).normalized() for i in range(len(P))];up=V((0,1,0)) if abs(T[0].y)<.9 else V((1,0,0));u=T[0].cross(up).normalized()
    def ring(k,q,u,v):return [bm.verts.new((P[k]+(u*math.cos(2*math.pi*i/seg)+v*math.sin(2*math.pi*i/seg))*q)*S) for i in range(seg)]
    O=[];I=[]
    for k in range(len(P)):
        u=(u-T[k]*u.dot(T[k])).normalized();v=T[k].cross(u);O.append(ring(k,rr[k],u,v))
        if ri:I.append(ring(k,ri,u,v))
    for G in(O,I):
        for a,b in zip(G,G[1:]):
            for i in range(seg):j=(i+1)%seg;bm.faces.new((a[i],a[j],b[j],b[i]))
    if ri:
        for a,b in((O[0],I[0]),(O[-1],I[-1])):
            for i in range(seg):j=(i+1)%seg;bm.faces.new((a[i],a[j],b[j],b[i]))
    else:bm.faces.new(O[0]);bm.faces.new(O[-1])
    return smooth(obj(n,bm,m),40)
def rod(n,a,b,r,m,seg=24,ri=None):return sweep(n,[a,b],r,m,seg,ri)
def frame3(o,org,ax,roll=None):
    """로컬 y축을 ax로, 원점을 org로"""
    ax=V(ax).normalized();z=V(roll) if roll else (V((0,1,0)) if abs(ax.y)<.9 else V((0,0,1)));x=ax.cross(z).normalized();z=x.cross(ax)
    o.matrix_world=Matrix((( x.x,ax.x,z.x,org[0]*S),(x.y,ax.y,z.y,org[1]*S),(x.z,ax.z,z.z,org[2]*S),(0,0,0,1)));return apply(o)
def lat(n,prof,org,ax,m,seg=64,ang=35):return frame3(lathe(n,prof,m,seg,ang=ang),org,ax)
def disc(n,r,y0,y1,org,ax,m,c=.4,seg=64,ri=0):return frame3(cyl(n,r,y0,y1,m,c,seg,ri),org,ax)
def cap(n,r,h,L,hx,org,ax,m,button=False,sr=None):
    """육각 홈 볼트. org=머리 바닥, ax=나사가 들어가는 방향"""
    p=[(0,-h),(r*.6,-h),(r*.88,-h*.5),(r,-.2),(r-.1,0),(0,0)] if button else [(0,-h),(r-.4,-h),(r,-h+.4),(r,-.2),(r-.2,0),(0,0)]
    q=lathe(n,p,m,48);boo(q,hexs(hx,-h-1,-h*.35));smooth(q,30)
    if L:q=join(n,[q,thread(n+'t',sr or r*.58,.8,0,L,m,seg=24)])
    return frame3(q,org,ax)
def nut(n,r,h,org,ax,m,nyl=None,ri=2.5):
    q=cyl(n,r,0,h,m,.35,6,ri=ri);q.data.polygons.foreach_set('use_smooth',[False]*len(q.data.polygons));L=[q]
    if nyl:L.append(cyl('ny',r*.74,h-.3,h+1.2,m,.3,40,ri=r*.62));L.append(cyl('ny',r*.62,h-.6,h+.9,nyl,.15,40,ri=ri))
    return frame3(join(n,L),org,ax)
def fuse(n,L,m,vox=.75,it=7,f=.5):
    """튜브를 한 덩어리로 합치고 이음매를 필렛처럼 둥글린다"""
    o=join(n,L);o.data.materials.clear();o.data.materials.append(m)
    a=o.modifiers.new('r','REMESH');a.mode='VOXEL';a.voxel_size=vox*S;a.use_smooth_shade=True
    b=o.modifiers.new('s','SMOOTH');b.factor=f;b.iterations=it;apply(o)
    for p in o.data.polygons:p.use_smooth=True
    return o
def gear(n,T,y0,y1,m,hole,org,wide=False,seg=12):
    pr=12.7/2/math.sin(math.pi/T);P=[]
    for i in range(T):
        for k in range(seg):
            a=2*math.pi*(i+k/seg)/T;q=abs(k/seg-.5)*2   # q=1 골, 0 이빨 끝
            P.append(((pr+3.1-6.9*min(1,max(0,q-.14)*1.45)**1.15)*math.cos(a),(pr+3.1-6.9*min(1,max(0,q-.14)*1.45)**1.15)*math.sin(a)))
    o=poly(n,P,y0,y1,m);boo(o,cyl('c',hole,y0-5,y1+5,seg=96));smooth(o,30);o.data.materials.clear();o.data.materials.append(m);o.location=V(org)*S;return apply(o),pr
def hairpin(cen,rad,far,yfar,ax,n=14):
    """cen을 감고 far(±yfar)로 나란히 가는 레일. w=레일 방향(cen에서 far로)"""
    d=(V(far)-V(cen));d.y=0;w=d.normalized();sn=max(.5,w.cross(V(ax).normalized()).length);P=[]
    for i in range(n+1):
        a=math.pi/2+math.pi*i/n;P.append(V(cen)+w*(math.cos(a)*rad/sn)+V((0,1,0))*math.sin(a)*rad)
    f=V(far);return [V((f.x,yfar,f.z))]+P+[V((f.x,-yfar,f.z))]
def zig(P0,P1,fr,s0=1):
    """두 레일 사이 지그재그 봉. P0,P1=(점,반폭)"""
    q=[]
    for i,t in enumerate(fr):
        c=V(P0[0]).lerp(V(P1[0]),t);y=P0[1]+(P1[1]-P0[1])*t;c.y=y*(s0 if i%2==0 else -s0);q.append(c)
    return q
RR=5.75
def build(m):
    D={};A=lambda k,o:D.__setitem__(k,o) or o;pa=m['paint'];HD=(HT-HB).normalized()
    # ===== 앞 프레임
    hd1=V((388.5,0,514.5));hd1=HT+(HB-HT).normalized()*22;hd2=HB+(HT-HB).normalized()*17
    up=hairpin(hd1,16+RR,NODE,46,HD);ho=hairpin(hd2,16+RR,NODE,46,HD)
    Z1=zig((hd1,20),(NODE,46),(.16,.38,.58,.78,.96));Z2=zig((hd2,20),(NODE,46),(.13,.42,.70,.95),-1)
    ls,le=V((452,0,297)),V((240,0,182));ld=(le-ls).normalized()
    F=[rod('h',HT,HB,16,pa,48),sweep('u',up,RR,pa),sweep('o',ho,RR,pa),rod('l',ls,le,7.9,pa,32),rod('nb',NODE+V((0,49.3,0)),NODE-V((0,49.3,0)),10.5,pa,40)]
    for q in(Z1,Z2):F+=[rod('z',a,b,2.75,pa,14) for a,b in zip(q,q[1:])]
    for c,w in((V((399.5,0,277)),34),(V((368,0,474)),30)):F.append(rod('b',c+V((0,w,0)),c-V((0,w,0)),5.2,pa,20))
    F.append(lat('fl',[(0,-16),(8.5,-16),(12,-6),(12,0),(0,0)],le,ld,pa))
    A('fframe',fuse('fframe',F,pa));hb=[]
    for c,w in((V((399.5,0,277)),34),(V((368,0,474)),30)):
        for s in(1,-1):hb.append(cap('b',4.6,3.4,0,2,c+V((0,s*w,0)),(0,-s,0),m['st'],True))
    A('fbolts',join('fbolts',hb))
    A('hlU',sweep('hlU',up,RR+.45,pa));A('hlH',sweep('hlH',ho,RR+.45,pa));A('hlZ1',join('hlZ1',[rod('z',a,b,3.2,pa,16) for a,b in zip(Z1,Z1[1:])]));A('hlZ2',join('hlZ2',[rod('z',a,b,3.2,pa,16) for a,b in zip(Z2,Z2[1:])]))
    # 아래 레일 분리부: 앞쪽 나사 축과 잠금 너트
    A('spig',join('spig',[lat('sp',[(0,0),(9.6,0),(9.6,14),(0,14)],le,ld,m['brs']),frame3(thread('t',9.9,1.25,1,13,m['brs'],.7),le,ld),lat('sp',[(0,14),(7.6,14),(7.0,30),(0,30)],le,ld,m['stm'])]))
    ln=[(0,0)];o=[]
    for i in range(240):
        a=2*math.pi*i/240;u=(i/240*20)%1;o.append(((15.2-1.1*(1 if u<.32 else 0))*math.cos(a),(15.2-1.1*(1 if u<.32 else 0))*math.sin(a)))
    k=poly('lnut',o,0,9.5,m['ano']);boo(k,cyl('c',10.0,-5,20));k.data.materials.clear();k.data.materials.append(m['ano']);bevel(k,.5,2,40);apply(k);smooth(k,30);A('lnut',frame3(k,le+ld*5.5,ld))
    # 헤드셋
    dn=-HD;A('hsL',join('hsL',[lat('a',[(12.9,-1),(17,-1),(18.6,2),(18.6,6),(17,8),(12.9,8)],HB,dn,m['pol']),lat('a',[(12.9,8.6),(16.6,8.6),(17.8,10.5),(17.8,13.5),(15,16),(12.9,16)],HB,dn,m['pol'])]))
    A('hsU',join('hsU',[lat('a',[(12.9,-1),(17,-1),(18.8,1.5),(18.8,6),(16.5,9),(12.9,9)],HT,HD,m['pol']),lat('a',[(12.9,9.6),(17,9.6),(18,12),(16.4,16),(12.9,17)],HT,HD,m['pol'])]))
    bd=lathe('bdg',[(16.05,-27),(16.35,-26.6),(16.35,26.6),(16.05,27)],m['st'],96);boo(bd,box('c',(-20,0,0),(60,80,80)));A('badge',frame3(bd,HT.lerp(HB,.45),HD,(0,1,0)))
    # ===== 뒤 프레임
    s1=STt*((273)/STt.z);s2=STt*(66/STt.z);ho2=hairpin(s1,17.5+RR,NODE,57,SX);di=hairpin(s2,17.5+RR,NODE,57,SX)
    Z3=zig((s1,22),(NODE,57),(.12,.40,.68,.95));Z4=zig((s2,22),(NODE,57),(.16,.42,.69,.95),-1);re=le+ld*31;lp=PIV+V((3,0,3))
    F=[rod('s',SX*(PIV.z+2),STt,17.5,pa,56),sweep('h',ho2,RR,pa),sweep('d',di,RR,pa),rod('l',le+ld*17,lp,7.9,pa,32),lat('e',[(0,16.2),(12.8,16.2),(12.8,22),(8.2,42),(0,42)],le,ld,pa),rod('pv',PIV+V((0,20,0)),PIV-V((0,20,0)),12,pa,40)]
    for s in(1,-1):
        F.append(rod('ey',NODE+V((0,s*50.2,0)),NODE+V((0,s*63.5,0)),13,pa,48));F.append(rod('v',NODE+V((0,s*56,-8)),le+ld*23+V((0,s*7,3)),2.9,pa,16))
    for q in(Z3,Z4):F+=[rod('z',a,b,2.75,pa,14) for a,b in zip(q,q[1:])]
    c2=V((-57,0,265));F.append(rod('b',c2+V((0,34,0)),c2-V((0,34,0)),5.2,pa,20))
    # 고무 콘 하우징
    cs=lat('hs',[(0,7),(29.3,7),(29.5,-3),(28.6,-12),(25.5,-24),(21,-34),(0,-34)],CO,CD,pa)
    F.append(cs);n=V((SX.z,0,-SX.x));bs=[]
    for t in(.62,.76):F.append(rod('b',STt*t,STt*t+n*21.5,4.4,pa,18));bs.append(cap('b',4,4,0,2,STt*t+n*21.5,-n,m['st']))
    u2=V((-ld.z,0,ld.x));u2=-u2 if u2.z<0 else u2
    for t in(75,140):p=le+ld*t;F.append(rod('b',p,p-u2*11.5,4.2,pa,18));bs.append(cap('b',4,4,0,2,p-u2*11.5,u2,m['st']))
    o=fuse('rframe',F,pa);boo(o,lat('c',[(0,16),(34,16),(34,2),(27.4,2),(27.4,-1),(26.8,-6),(21.5,-13),(0,-13)],CO,CD,pa));smooth(o,40)
    for s in(1,-1):boo(o,rod('c',NODE+V((0,s*57,0)),NODE+V((0,s*80,0)),8.2,m['hole'],40));boo(o,rod('c',NODE+V((0,s*45,0)),NODE+V((0,s*80,0)),4.2,m['hole'],24))
    boo(o,lat('c',[(0,10),(10.2,10),(10.2,30),(0,30)],le,ld,m['hole']))
    A('rframe',smooth(o,40))
    for s in(1,-1):bs.append(cap('b',4.6,3.4,0,2,c2+V((0,s*34,0)),(0,-s,0),m['st'],True))
    for t in(-9,9):
        p=CO-CD*15+SX*t
        for s in(1,-1):bs.append(cap('b',3.2,2,0,1.5,p+V((0,s*(27.4-.012*t*t),0)),(0,-s,0),m['st'],True))
    A('rbolts',join('rbolts',bs))
    A('hlR',sweep('hlR',ho2,RR+.45,pa));A('hlD',sweep('hlD',di,RR+.45,pa));A('hlZ3',join('hlZ3',[rod('z',a,b,3.2,pa,16) for a,b in zip(Z3,Z3[1:])]));A('hlZ4',join('hlZ4',[rod('z',a,b,3.2,pa,16) for a,b in zip(Z4,Z4[1:])]))
    A('hlV',join('hlV',[rod('v',NODE+V((0,s*56,-8)),le+ld*23+V((0,s*7,3)),3.4,pa,16) for s in(1,-1)]))
    A('king',join('king',[cap('k',7.6,6,0,3,NODE+V((0,-58,0)),(0,1,0),m['st']),rod('ks',NODE+V((0,-58,0)),NODE+V((0,46,0)),4,m['st'],32),frame3(thread('kt',4,1.25,0,14,m['st'],.7),NODE+V((0,44,0)),(0,1,0))]))
    A('kingn',cap('kn',7.6,6,0,3,NODE+V((0,58,0)),(0,-1,0),m['st']))
    # ===== 고무 콘
    # 안쪽 알루미늄 컵, 고무, 알루미늄 링
    CP=[(0,-12),(20.8,-12),(26.2,-5.5),(27.0,-.5),(27.6,0),(27.6,3.2),(26.2,3.2),(25.4,1.2),(19.6,1.2),(18.6,-7),(0,-7)]
    CR=[(26,1.4),(26.1,3.6),(24.6,4.6),(24.0,7.6),(22.4,12),(19.6,17),(16.0,21.4),(12.3,24.6),(11.9,24.4),(11.9,13.5),(13.6,10.8),(16.2,7.2),(18.4,1.4)]
    def cr(P,k=5):
        Q=[]
        for i in range(len(P)-1):
            a,b,c,d=(P[max(0,min(len(P)-1,i+j))] for j in(-1,0,1,2))
            for j in range(k):
                t=j/k;Q.append(tuple(.5*(2*b[z]+(c[z]-a[z])*t+(2*a[z]-5*b[z]+4*c[z]-d[z])*t*t+(3*b[z]-a[z]-3*c[z]+d[z])*t**3) for z in(0,1)))
        return Q+[P[-1]]
    CR=CR[:2]+cr(CR[2:8])+CR[8:9]+cr(CR[9:13])
    CI=[(9.6,25.6),(11.8,25.6),(11.8,13),(0,13),(0,16),(9.6,16)]
    A('cup',lat('cup',CP,CO,CD,m['al'],128));A('cone',lat('cone',CR,CO,CD,m['rub'],128,60));A('cins',lat('cins',CI,CO,CD,m['al'],96))
    D['_cone']=(CP,CR,CI)
    A('coll',lat('coll',[(0,17),(9.3,17),(9.3,26.4),(15.6,26.4),(16.4,27.2),(16.4,33.4),(15.6,34.2),(0,34.2)],CO,CD,m['al'],96))
    # ===== 뒤 삼각
    B0=V((0,0,0));dy=66;st0=CO+CD*42;F=[lat('ap',[(0,34.4),(14.6,34.4),(15,37),(13,46),(0,50)],CO,CD,pa),rod('bb',V((0,34,0)),V((0,-34,0)),20,pa,56),rod('bp',PIV+V((0,34,0)),PIV+V((0,22,0)),13,pa,40),rod('bp',PIV-V((0,34,0)),PIV-V((0,22,0)),13,pa,40)]
    F.append(rod('br',V((-4,28,0)),PIV+V((0,28,0)),10,pa,30));F.append(rod('br',V((-4,-28,0)),PIV-V((0,28,0)),10,pa,30))
    F.append(rod('str',st0+V((2,0,-6)),V((-34,0,14)),9.5,pa,32))
    F.append(rod('yo',V((-36,0,14)),V((-4,0,0)),13,pa,32))
    for s in(1,-1):
        F.append(rod('ss',st0+V((0,s*7,-2)),V((-411,s*dy,2)),7.2,pa,24))
        F.append(sweep('cs',[V((-6,s*24,-2)),V((-90,s*30,-8)),V((-200,s*44,-19)),V((-392,s*dy,-40))],[11,10.4,9,6],pa,24,sub=8))
        F.append(rod('sb',V((-218,s*29,141)),V((-218,0,141)),6,pa,20))
    # 펌프 걸이 모양의 B 고리
    pb=poly('pb',[(-92,120),(-76,127),(-70,119),(-73,110),(-65,103),(-66,92),(-80,84)],-2.6,2.6,pa);F.append(pb)
    A('tri',fuse('tri',F,pa,.8))
    A('bbs',join('bbs',[disc('a',20.6,34,40,(0,0,0),(0,s,0),m['ano'],.6,64,ri=9) for s in(1,-1)]+[rod('x',V((0,62,0)),V((0,-62,0)),8,m['st'],40)]))
    A('pbolt',join('pb',[cap('p',8,4,0,3,PIV-V((0,34,0)),(0,1,0),m['st'],True),cap('p',8,4,0,3,PIV+V((0,34,0)),(0,-1,0),m['st'],True)]))
    # ===== 포크 (바깥 포크)
    J=lambda s:HB+AX*s
    F=[lat('cr',[(0,15.5),(15.8,15.5),(16.4,20),(16,40),(12.6,46),(0,46)],HB,AX,pa)]
    ff=V((.302,0,-.953))
    for s in(1,-1):
        F.append(sweep('lg',[J(21)+V((0,s*1,0)),V((467.5,s*17,246)),V((470.5,s*36,221)),V((478,s*48,196)),V((489,s*54.5,166)),V((501,s*57,134)),V((525,s*FL,70)),V((549,s*FL,6)),V((551.5,s*FL,.5)),V((553,s*FL,-3))],[11.5,11.5,11.5,11.5,11.5,11.3,11,10.4,8.6,5],pa,32,sub=8))
        F.append(rod('tg',V((551,s*FL,10)),LR+V((0,s*FL,0)),4.3,pa,24));F.append(rod('ey',LR+V((0,s*(FL+4.6),0)),LR+V((0,s*(FL-4.6),0)),8.2,pa,36))
    o=fuse('fork',F,pa);boo(o,lat('c',[(0,30),(12.6,30),(12.6,80),(0,80)],HB,AX,pa));A('fork',smooth(o,40))
    sl=-(HT-HB).length;A('steer',lat('steer',[(11.1,sl-22),(12.7,sl-22),(12.7,44),(11.1,44)],HB,AX,m['stm'],64))
    # 조향관 안: 스프링, 베어링, 봉. 좌표 = HB에서 AX 방향(+ 아래)
    sp=[];turns=15;L0,L1=-196,-44
    def coil(L0,L1,turns=15,r=8.1,w=1.7):
        P=[]
        for i in range(turns*20+1):
            a=2*math.pi*i/20;t=i/(turns*20);e=min(1,t*turns/1.5,(1-t)*turns/1.5);P.append((r*math.cos(a),L0+w+(L1-L0-2*w)*t,r*math.sin(a)))
        return P
    D['_coil']=coil;A('spring',frame3(sweep('spring',coil(L0,L1),1.7,m['pol'],10),HB,AX))
    A('pin',join('pin',[rod('pn',J(-199)+V((0,17,0)),J(-199)-V((0,17,0)),3,m['st'],24),lat('ps',[(0,-203),(10.4,-203),(10.4,-196.5),(0,-196.5)],HB,AX,m['al'])]))
    A('bear',lat('bear',[(4.6,-44),(10.4,-44),(10.9,-43),(10.9,-37),(9.6,-36),(9.6,-26),(10.9,-25),(10.9,-19),(10.4,-18),(6.4,-18),(6.4,-26),(4.6,-30)],HB,AX,m['wht'],64))
    A('rod',join('rod',[frame3(sph('q',6.1,(0,0,0),m['st']),J(-25),AX),lat('r',[(0,-24),(3.9,-24),(3.9,74),(0,74)],HB,AX,m['st'],32),frame3(thread('t',4,1,20,70,m['st'],.6,24),HB,AX)]))
    A('adj',join('adj',[lat('a',[(4,36),(7.6,36),(8,37),(8,57),(7.4,58),(4,58)],HB,AX,m['al'],48),frame3(cyl('h',8.2,58,63,m['st'],.5,6,ri=4),HB,AX),frame3(cyl('h',7.6,63.4,67,m['st'],.5,6,ri=4),HB,AX)]))
    A('bump',lat('bump',[(4,67.5),(10.5,67.5),(13.6,69),(14,71),(14,74.5),(12.5,77),(4,77)],HB,AX,m['rub'],64))
    # ===== 스터럽
    top=V((511,0,203));F=[]
    arc=[V((596,FL,-6)),V((566,51,78)),V((540,44,146)),V((525,37,184)),V((514,24,201)),V((511,8,205)),V((511,-8,205)),V((514,-24,201)),V((525,-37,184)),V((540,-44,146)),V((566,-51,78)),V((596,-FL,-6))]
    arc=[V((598,FL,-12))]+arc+[V((598,-FL,-12))];F.append(sweep('ar',arc,[4.4]+[6.4]*(len(arc)-2)+[4.4],pa,24,sub=8));tb=box('tg',(0,0,0),(30,24,13),pa,2);tb.matrix_world=Matrix.Translation((J(83)+V((8,0,1)))*S)@Matrix.Rotation(R(19.9),4,'Y');F.append(apply(tb))
    for s in(1,-1):
        F.append(rod('tg',V((595,s*FL,-4)),LF+V((0,s*FL,0)),4.3,pa,24));F.append(rod('ey',LF+V((0,s*(FL+4.6),0)),LF+V((0,s*(FL-4.6),0)),8.2,pa,36))
        d=poly('dp',[(606,-28),(618,-26),(626,-36),(627,-47),(620,-56),(612,-56),(606,-48)],-3,3,pa);d.location.y=s*(FL-3)*S;F.append(apply(d))
    A('stir',fuse('stir',F,pa))
    # ===== 링크 (한쪽에 두 장)
    def plate(n):
        a=math.atan2((LF-LR).z,(LF-LR).x);L=(LF-LR).length;P=[]
        for t in range(90,271,10):P.append((10.2*math.cos(R(t)),10.2*math.sin(R(t))))
        for i in range(1,12):x=L*i/12;P.append((x,-(10.2-2.9*math.sin(math.pi*i/12)**2)))
        for t in range(-90,91,10):P.append((L+10.2*math.cos(R(t)),10.2*math.sin(R(t))))
        for i in range(11,0,-1):x=L*i/12;P.append((x,10.2-2.9*math.sin(math.pi*i/12)**2))
        o=poly(n,P,-1.5,1.5,m['stm']);
        for x in(0,L*.555,L):c=cyl('c',2.7,-9,9,c=.02,seg=32);c.location.x=x*S;boo(o,c)
        o.data.materials.clear();o.data.materials.append(m['stm']);bevel(o,.45,2,40);apply(o);smooth(o,30);o.rotation_euler.y=-a;return apply(o)
    mid=LR.lerp(LF,.555)
    for s,t in((-1,'R'),(1,'L')):
        for k,y in(('o',FL+9.1),('i',FL-9.1)):
            p=plate('lk'+k+t);p.location=V((LR.x,s*y,LR.z))*S;A('lk'+k+t,apply(p))
        for j,c in(('r',LR),('f',LF)):
            for k,y in(('o',FL+6.1),('i',FL-6.1)):A(f'fw{j}{k}{t}',disc('w',8.6,-1.4,1.4,(c.x,s*y,c.z),(0,1,0),m['grn'],.3,56,ri=4.2))
        A('rs'+t,disc('rs',6.6,-7.2,7.2,(mid.x,s*FL,mid.z),(0,1,0),m['reds'],.5,48,ri=2.6))
        for j,c in(('r',LR),('m',mid),('f',LF)):
            A(f'lb{j}{t}',cap('b',4.7,2.7,22,1.6,(c.x,s*(FL-10.7),c.z),(0,s,0),m['st'],True,2.5));A(f'ln{j}{t}',nut('n',4.7,3.6,(c.x,s*(FL+11.4),c.z),(0,s,0),m['st'],m['blu']))
            A(f'lw{j}{t}',disc('w',4.9,0,.8,(c.x,s*(FL+10.6),c.z),(0,s,0),m['st'],.15,40,ri=2.6))
    return D
