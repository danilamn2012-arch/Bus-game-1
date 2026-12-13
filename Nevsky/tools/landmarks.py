"""Generate original Blender mesh studies for the historic buildings of Nevsky.
Run: blender -b --factory-startup --python tools/landmarks.py
Units are metres. Local X runs along a façade, its street is on the -Y side.
Each landmark is batched by surface finish, with daylight occlusion and UVs.
"""
import bpy
import sys
import random as R
from pathlib import Path
from math import *
from mathutils import Vector, Matrix
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'game' / 'world' / 'landmarks'
OUT.mkdir(exist_ok=True, parents=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version = 0
FONT = bpy.data.fonts.load('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf')
FINISH = {
    # roughness, metallic
    'stone':(.81,0), 'metal':(.4,.51), 'glass':(.19,.42),
    'gold':(.27,.57), 'window':(.25,.32), 'sign':(.34,.18),
    'leaf':(.93,0), 'gallery':(.22,.38), 'books':(.26,.26)
}
MATS = {}
for k,(rough,metal) in FINISH.items():
    m = bpy.data.materials.new('lm_'+k)
    m.use_nodes = True
    m.use_backface_culling = True
    bs = m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Metallic'].default_value = metal
    bs.inputs['Roughness'].default_value = rough
    v = m.node_tree.nodes.new('ShaderNodeVertexColor')
    v.layer_name='StoneColor'
    m.node_tree.links.new(v.outputs['Color'],bs.inputs['Base Color'])
    MATS[k]=m
THEMES = {}
def color(name,s,mat='stone'):
    vals = [int(s[i:i+2],16)/255 for i in [0,2,4]]
    THEMES[name] = (mat,tuple(((c+.055)/1.055)**2.4 if c>.04045 else c/12.92 for c in vals))
for k,s in dict(ivory='efe4c8', shade='877561', rock='92887b', granite='70584b',
    ledge='b7a995', dark='393530', butter='e7bb76', honey='e1c298',
    sand='c8ae8a', chalk='e9e2d4', cream='ddcca8', pale='f2ebdc', 
    copperstone='948682', ironstone='736762', door='492d20',
    white='e5e2d8', slate='64574b', brown='735443', brick='a65a42',
    grass='58763e', shadow='3c5030', night='161c23', blue='496884',
    sienna='a26845', paving='a09488', wall='d6d3c7', taupe='ac9e94').items():
    color(k,s)
for k,s in dict(copper='36766f',bronze='394740',crown='5d9787',seam='34494e',
    roof='4e666e',black='252c2b', chrome='aaaa9d', wire='544935',
    lightroof='799396', slateblue='465361', bluegreen='468b83').items(): color(k,s,'metal')
for k,s,mat in [('gilt','edbd65','gold'),('brass','a48852','gold'),('glass','496977','glass'),
    ('teal','588588','glass'),('window','5d7681','window'),('darkglass','28323b','glass'),
    ('pane','7a9498','gallery'),('books','ffffff','books'),('sign','fed896','sign'),('leaf','718443','leaf')]:
    color(k,s,mat)
T=Matrix.Identity(4)
@contextmanager
def place(x=0,y=0,z=0,a=0,s=1):
    global T
    before=T
    sv=(s,s,s) if isinstance(s,(float,int)) else s
    T=T@Matrix.Translation((x,y,z))@Matrix.Rotation(a,4,'Z')@Matrix.Diagonal((*sv,1))
    yield
    T=before

def start(name):
    global V,F,C,MI,NAME
    NAME=name
    V=[];F=[];C=[];MI=[]
    R.seed('Neva'+name)
def mesh(mat,verts,faces,shade=1,smooth=False):
    key,col=THEMES[mat]
    idx=list(MATS).index(key)
    start=len(V)
    # fine per-building variations are baked, sparing draw calls
    value=shade*R.uniform(.95,1.04)
    V.extend(T@Vector(v) for v in verts)
    C.extend([tuple(min(1,v*value) for v in col)+(1,)]*len(verts))
    for f in faces:
        F.append(tuple(i+start for i in f))
        MI.append((idx,smooth))
def finish(offset=(0,0,0)):
    m=bpy.data.meshes.new(NAME)
    m.from_pydata(V,[],F)
    for k in MATS.values():m.materials.append(k)
    layer=m.color_attributes.new(name='StoneColor',type='BYTE_COLOR',domain='POINT')
    for item,c in zip(layer.data,C):item.color=c
    uv=m.uv_layers.new(name='facade')
    for f,(i,smooth) in zip(m.polygons,MI):
        f.material_index=i; f.use_smooth=smooth
        n=f.normal
        axis=max(range(3),key=lambda j:abs(n[j]))
        for li in f.loop_indices:
            v=V[m.loops[li].vertex_index]
            if i==list(MATS).index('books'):
                uv.data[li].uv=[(0,0),(1,0),(1,1),(0,1)][li-f.loop_start]
            else:
                uv.data[li].uv=(v[0 if axis!=0 else 1]*.27,v[2 if axis!=2 else 1]*.27)
    m.update()
    obj=bpy.data.objects.new(NAME,m)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=obj
    obj.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(OUT/(NAME+'.glb')),export_format='GLB',use_selection=True,
        export_animations=False,export_cameras=False,export_lights=False,export_yup=True,export_vertex_color='ACTIVE')
    obj.location=offset
    print(NAME,len(V),'vertices',len(F),'faces',flush=True)
    return obj

def box(m,x,y,z,w,d,h,k=1):
    a=w*.5;b=d*.5;c=h*.5
    vs=[(x+i*a,y+j*b,z+l*c) for l in (-1,1) for i,j in [(-1,-1),(1,-1),(1,1),(-1,1)]]
    mesh(m,vs,[(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)],k)
def front(m,x,y,z,w,h,k=1):
    a=w/2;b=h/2
    mesh(m,[(x-a,y,z-b),(x+a,y,z-b),(x+a,y,z+b),(x-a,y,z+b)],[(0,1,2,3)],k)
def extrude(m,poly,y1,y2,k=1):
    # polygon counter-clockwise in X,Z
    n=len(poly);j=list(range(n))
    vs=[(x,y,z) for y in (y1,y2) for x,z in poly]
    fs=[j,list(reversed(range(n,n*2)))]+[(i,i+n,(i+1)%n+n,(i+1)%n) for i in j]
    mesh(m,vs,fs,k)
def plan(m,poly,z1,z2,k=1):
    n=len(poly);j=list(range(n))
    vs=[(x,y,z) for z in (z1,z2) for x,y in poly]
    fs=[list(reversed(j)),list(range(n,n*2))]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in j]
    mesh(m,vs,fs,k)
def turn(m,x,y,profile,n=16,k=1,smooth=True):
    # base to top, (radius,height)
    vs=[(x+r*cos(a*tau/n),y+r*sin(a*tau/n),z) for r,z in profile for a in range(n)]
    fs=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j)
        for i in range(len(profile)-1) for j in range(n)]
    fs.extend([tuple(reversed(range(n))),tuple(range(len(vs)-n,len(vs)))])
    mesh(m,vs,fs,k,smooth)
def rod(m,x,y,z,r,h,n=12,k=1):
    turn(m,x,y,[(r,z),(r,z+h)],n,k)
def beam(m,A,B,r,r2=None,n=6,k=1):
    a=Vector(A);b=Vector(B);axis=(b-a).normalized()
    x=axis.orthogonal().normalized();y=axis.cross(x).normalized()
    vs=[pt+rr*(x*cos(i*tau/n)+y*sin(i*tau/n)) for pt,rr in ((a,r),(b,r if r2 is None else r2)) for i in range(n)]
    fs=[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)]
    fs.extend([tuple(reversed(range(n))),tuple(range(n,2*n))])
    mesh(m,vs,fs,k,True)
def bead(m,x,y,z,r,b=None,c=None,n=10,k=1):
    with place(x,y,z,s=(r,b or r,c or r)):
        h=max(3,n//2)
        turn(m,0,0,[(max(.004,sin(pi*i/h)),-cos(pi*i/h)) for i in range(h+1)],n,k)
def line(m,points,r,n=5):
    for a,b in zip(points,points[1:]):beam(m,a,b,r,n=n)
def arch(m,x,y,z,r,t,d,n=12,b=None,k=1,span=pi):
    # curved moulding from right to left
    b=b if b is not None else r
    angles=[(pi-span)/2+span*i/n for i in range(n+1)]
    vs=[(x+(r+dr)*cos(a),y+dy,z+(b+dr)*sin(a)) for a in angles for dr,dy in [(0,0),(t,0),(t,d),(0,d)]]
    fs=[(i*4+j,i*4+(j+1)%4,(i+1)*4+(j+1)%4,(i+1)*4+j) for i in range(n) for j in range(4)]
    mesh(m,vs,fs,k)
def opening(m,x,y,z,w,h,rise=None,n=12,k=1):
    rr=rise if rise is not None else w*.5
    z0=z+h-rr
    poly=[(x-w/2,z),(x+w/2,z)]+[(x+w*.5*cos(i*pi/n),z0+rr*sin(i*pi/n)) for i in range(n+1)]
    mesh(m,[(a,y,b) for a,b in poly],[list(range(len(poly)))],k)
def printtext(text,x,y,z,width,height,mat='sign',depth=.02):
    curve=bpy.data.curves.new('Inscription','FONT')
    curve.font=FONT
    curve.resolution_u=3;curve.body=text;curve.extrude=depth
    curve.align_x='CENTER';curve.align_y='CENTER'
    obj=bpy.data.objects.new('Inscription',curve);bpy.context.collection.objects.link(obj)
    deps=bpy.context.evaluated_depsgraph_get()
    m=bpy.data.meshes.new_from_object(obj.evaluated_get(deps))
    sx=width/max(v.co.x for v in m.vertices)*.5
    hmin=min(v.co.y for v in m.vertices);hmax=max(v.co.y for v in m.vertices)
    sz=height/(hmax-hmin)
    mesh(mat,[(x+v.co.x*sx,y-v.co.z,z+(v.co.y-.5*(hmax+hmin))*sz) for v in m.vertices],
        [tuple(p.vertices) for p in m.polygons])
    bpy.data.objects.remove(obj,do_unlink=True);bpy.data.meshes.remove(m);bpy.data.curves.remove(curve)
def pediment(x,y,z,w,h,d,m='ivory',inside='honey'):
    extrude(m,[(x-w/2,z),(x+w/2,z),(x,z+h)],y,y+d)
    extrude(inside,[(x-w*.4,z+.09*h),(x+w*.4,z+.09*h),(x,z+.85*h)],y-.018,y)
    for i in [-1,1]:
        beam(m,(x+i*w*.53,y-.07,z-.05*h),(x,y-.07,z+h*1.03),h*.055,n=6)
    box(m,x,y,z,w*1.05,.72,h*.10)
def human(x,y,z,h,m='bronze',style=0):
    # draped statuary
    with place(x,y,z,s=h):
        turn(m,0,0,[(.127,0),(.11,.18),(.087,.36),(.11,.56),(.084,.63),(.133,.77),(.092,.795),(.04,.818),(.041,.862)],9)
        bead(m,0,-.013,.917,.066,.074,.093)
        bead(m,0,.002,.952,.071,.072,.054,n=8,k=.75)
        for i in [-1,1]:
            e=(i*.185,-.04,.59+.075*style*i);hand=(i*.14,-.143,.515+.205*style*i)
            beam(m,(i*.089,0,.765),e,.056,.037)
            beam(m,e,hand,.038,.024)
            bead(m,*hand,.032,n=6)
            beam(m,(i*.073,-.025,.6),(i*.081,-.103,.015),.018,.034)
            bead(m,i*.05,-.076,.03,.046,.09,.031,n=6)
        beam(m,(-.094,-.08,.739),(.081,-.082,.514),.043,.031)

def balustrade(x,y,z,w,h,m='bronze',thin=.037,count=8,ornate=False):
    for dz in [0,h]:box(m,x,y,z+dz,w,.1,thin*1.9)
    for i in range(count+1):
        a=x+w*(i/count-.5)
        box(m,a,y,z+h*.5,thin,.088,h,k=.85)
        if ornate and i<count:
            b=w/count
            line('brass',[(a,y-.041,z+.5*h),(a+b*.5,y-.041,z+.92*h),(a+b,y-.041,z+.5*h),(a+b*.5,y-.041,z+.08*h),(a,y-.041,z+.5*h)],.023,4)
def scroll(x,y,z,r,m='copper'):
    line(m,[(x+r*cos(i*.64)*(1-i*.083),y,z+r*sin(i*.64)*(1-i*.083)) for i in range(11)],r*.115)
def singer_bay(special=False,corner=False,index=0):
    w=3.56 if special else 3.26
    # granite socle with oversized architrave
    box('ironstone',0,.33,3.55,4.68,.7,7.1)
    box('slate',0,-.074,.44,4.7,.45,.82)
    box('shade',0,-.085,6.83,4.68,.32,.5)
    box('granite',0,-.16,7.08,4.7,.47,.23)
    opening('bronze',0,-.16,.52,3.52,5.96,1.42)
    opening('window' if index%3 else 'teal',0,-.186,.74,3.06,5.53,1.3,k=1.38)
    arch('slate',0,-.27,5,1.67,.24,.31,12,1.29)
    for i in (-1,1):
        box('black',1.57*i,-.217,2.85,.19,.12,4.47)
        for j in range(11):
            box('ironstone',2.129*i,-.186,.946+j*.379,.49,.42,.344)
        box('slate',2*i,-.207,5.08,.72,.54,.24)
        if special:
            bead('gilt',i*1.89,-.53,4.54,.21,.23,.33,n=8)
            beam('brass',(i*1.89,-.539,4.38),(i*1.89,-.539,2.12),.113,.06)
            bead('gilt',i*1.89,-.544,2.09,.135)
    for z in [3.96,4.26]:box('brass',0,-.253,z,3.08,.1,.092)
    for i in (-1,1):box('brass',i*.66,-.247,5.176,.063,.1,1.78)
    if special:
        for i in [-1,1]:
            box('door',i*.74,-.212,2.32,1.456,.09,3.24)
            front('darkglass',i*.74,-.267,2.42,1.229,2.59)
            box('gilt',i*.123,-.322,2.14,.051,.056,.61)
        for i in range(3):box('rock',0,-.3-i*.19,.237*(3-i)/2,3.2+i*.2,.45,.237*(3-i))
        box('black',0,-.37,7.76,3.89,.38,1.07)
        box('brass',0,-.58,7.76,3.67,.058,.86)
        front('door',0,-.621,7.76,3.57,.745)
        printtext('КОМПАНIЯ ЗИНГЕРЪ' if corner else 'ДОМЪ КНИГИ',0,-.664,7.773,3.38,.447)
    else:
        front('books',0,-.253,2.226,2.971,3.271)
        box('wire',0,-.276,2.241,.073,.081,3.287)
        front('sign',0,-.266,2.065,2.88,.037)
        for i in [-1,1]:box('brass',i*1.478,-.289,2.266,.071,.089,3.348)
        for i in range(4):
            bead('bronze',-.88+i*.58,-.203,7.627,.264,.14,.278,n=6)
    box('ledge',0,-.139,8.231,4.71,.492,.222)
    # upper elevation, rock-faced ashlar, opulent iron balconies
    box('wall',0,.28,13.87,4.68,.581,13.67)
    t=20.42 if special else 17.45
    opening('black',0,-.144,8.347,w+.12,t-8.347)
    opening('pane' if index%2 else 'glass',0,-.173,8.412,w-.18,t-8.493)
    for j in (-1,1):
        for level in range(3):
            box('wall',j*2.091,-.08,9.848+3.208*level,.527,.27,3.18,k=.96)
            for k in range(1,6):front('taupe',j*2.096,-.219,8.31+3.208*level+.535*k,.51,.026)
        box('brass',j*w*.166,-.226,(t+8.177)*.5,.098,.127,t-8.75)
        box('brown',j*(w*.5-.045),-.218,(t+8.266-1.6)*.5,.127,.146,t-8.266-1.6)
    for i in range(2+(1 if special else 0)):
        z=11.39+i*3.1
        box('brass',0,-.267,z,w,.223,.43)
        front('gilt',0,-.381,z+.123,w,.076)
        box('slate',0,-.31,z+.189,w+.32,.42,.133)
        balustrade(0,-.496,z+.307,w+.18,.691,count=6,ornate=i==0 or special)
    arch('taupe',0,-.24,t-(w+.125)*.5,w*.5+.0625,.157,.266)
    arch('slate',0,-.186,t-w/2,w/2-.116,.103,.08)
    box('ledge',0,-.093,17.92,4.689,.393,.25)
    if special:
        for i in [-1,1]:
            human(i*1.995,-.466,14.116,3.794,'copper',-i)
            for j in range(4):
                beam('crown',(i*1.99,-.304,16.897),(i*(2.688-j*.127),-.451,18.212-j*.254),.132,.033)
            scroll(i*2.069,-.449,14.207,.296)
        for r,y,m in [(1.908,-.388,'bronze'),(2.07,-.318,'chalk'),(2.29,-.225,'slate')]:
            arch(m,0,y,t-w/2,r,.195,.51,18)
        for i in range(1,6):
            a=pi*i/6
            beam('brass',(cos(a)*.59,-.267,t-w/2+.59*sin(a)),(cos(a)*1.69,-.267,t-w/2+1.69*sin(a)),.044)
        arch('wire',0,-.31,t-w/2,.545,.097,.083)
        arch('copper',0,-.43,20.56,.228,.147,.38)
        for i in [-1,1]:scroll(i*.414,-.466,20.89,.393)
    else:
        for i in [-1,0,1]:
            box('ironstone',i*1.522,-.053,19.1,1.397,.24,1.93)
            front('darkglass',i*1.522,-.182,19.14,1.056,1.62)
            box('bronze',i*1.522,-.24,19.11,.086,.16,1.66)
            for side in (-1,1):
                box('taupe',i*1.522+side*.594,-.174,19.102,.178,.16,1.881)
                rod('brass',i*1.522+side*.594,-.261,18.329,.078,1.604,6)
        for z,d,h,m in [(20.19,.47,.32,'taupe'),(20.37,.67,.127,'chalk'),(20.53,.39,.173,'ledge')]:
            box(m,0,-.138,z,4.69,d,h)
        balustrade(0,-.2,20.62,4.656,.75,'wall',.13,13)
        box('wall',0,.487,21.739,1.65,1.41,2.367)
        opening('darkglass',0,-.229,20.82,1.14,2.116,.48)
        box('brass',0,-.275,21.858,.061,.16,2)
        arch('chalk',0,-.397,22.386,.66,.33,.932,n=8,b=.586)
        arch('slate',0,-.314,22.386,.99,.091,.856,n=8,b=.917)
    if not corner:
        extrude('slateblue',[(-2.342,0),(2.342,0),(2.342,1),(-2.342,1)],.5,2.2,k=.65)
        for i in [-1,1]: beam('black',(i*2.214,.196,20.306),(i*2.214,2.872,23.398),.051)
def singer():
    start('singer')
    # centre the Nevsky façade, chamfer the corner by the canal
    w=4.666; b=4.4; width=5*w+b; depth=10*w+b
    with place(width*.5,0):
        poly=[(-b,.02),(-.02,b),(-.02,depth),(-width,depth),(-width,.02)]
        plan('ironstone',poly,.02,7)
        plan('taupe',poly,7,20.54)
        plan('slateblue',[(-b-.2,.22),(-.22,b+.2),(-.22,depth),(-width,depth),(-width,.22)],20.53,20.72)
        box('slateblue',-width*.5-1,depth*.5+1,22.114,width-3,depth-3,2.671)
        for n in range(2):
            with place(-width if n==0 else -.03,.045 if n==0 else b,0,pi*.5*n):
                for i in range(5+5*n):
                    idx=4-i if n==0 else i
                    with place((i+.5)*w):
                        singer_bay(idx==2,False,idx)
                for i in range((5+5*n)*2):
                    x=(i+.5)*w*.5
                    mesh('slateblue',[(x-1.178,.12,20.51),(x+1.178,.12,20.51),(x+1.178,2.83,23.495),(x-1.178,2.83,23.495)],[(0,1,2,3)])
                    beam('seam',(x-1.17,.109,20.52),(x-1.17,2.82,23.501),.048)
        with place(-b*.5,b*.5,0,pi/4,s=(1.34,1,1)):
            singer_bay(True,True)
            # gilded eagle above the entrance
            bead('bronze',0,-.3,21.896,.38,.38,.86)
            for i in [-1,1]:
                for j in range(6):
                    beam('copper',(i*.253,-.318,21.591),(i*(1.576-j*.136),-.341,23.33-.216*j),.18,.031)
                bead('gilt',i*.155,-.481,22.695,.151)
        # glass lantern, copper ribs and diagonal gilt equator on the globe
        with place(-4.825,4.825):
            turn('copper',0,0,[(3.76,20.92),(4.09,21.079),(4.02,21.446),(3.39,22.412),(3.56,22.712)],32)
            ribs=[(3.38,22.689),(3.3,24.142),(3.094,25.89),(2.682,27.56),(2.222,28.818),(1.57,29.469)]
            turn('glass',0,0,ribs,32)
            for z,r,h in [(22.731,3.53,.32),(24.67,3.315,.092),(26.767,3.019,.087),(28.654,2.443,.33),(29.156,2.254,.26)]:
                rod('copper',0,0,z,r,h,32)
            for i in range(24):
                a=tau*i/24
                line('copper' if i%3==0 else 'bronze',[(cos(a)*(r+.066),sin(a)*(r+.066),z) for r,z in ribs],.095 if i%3==0 else .052)
                if i%3==0:bead('crown',cos(a)*2.354,sin(a)*2.354,28.51,.241,.241,.576)
            turn('copper',0,0,[(2.036,29.269),(1.818,29.61),(.852,30.429),(.737,31.25),(.624,31.726)],24)
            for i in range(16):
                a=i*tau/16
                line('crown',[(r*cos(a),r*sin(a),z) for r,z in [(2.194,29.31),(1.245,30.174),(.832,31.334)]],.094)
            for i in range(3):
                with place(0,0,0,i*tau/3+pi/4):
                    human(0,-.638,30.098,2.411,'copper',1)
                    for j in [-1,1]:beam('crown',(j*.257,-.694,31.947),(j*.45,-.916,32.603),.108,.039)
            bead('pane',0,0,33.639,1.451,n=24)
            for i in range(14):
                a=i*tau/14
                line('black',[(1.49*cos(a)*sin(j*pi/10),1.49*sin(a)*sin(j*pi/10),33.639+1.49*cos(j*pi/10)) for j in range(11)],.038,4)
            for i in range(-2,3):rod('bronze',0,0,33.614+i*.48,sqrt(1.524**2-(i*.48)**2),.055,24)
            global T
            with place(0,0,33.639,pi/4):
                T=T@Matrix.Rotation(-.444,4,'Y')
                rod('brass',0,0,-.297,1.536,.594,32)
                for i in [-1,1]:rod('gilt',0,0,i*.308,1.553,.068,32)
        for i in range(5):
            box('taupe',3-width,5+i*9,24.22,.93,1.25,2.39)
            box('slate',3-width,5+i*9,25.426,1.122,1.53,.21)
    return finish()

def column(x,y,z,h,r,m='ivory',rich=False):
    box('ledge',x,y,z+.016*h,r*2.67,r*2.67,.032*h)
    turn(m,x,y,[(r*u,z+h*v) for u,v in [(1.26,.032),(1.24,.058),(1,.073),(.844,.848),(.96,.862),(.87,.884),(1.239,.967)]],12 if rich else 9)
    box(m,x,y,z+.983*h,r*2.66,r*2.66,.034*h)
    if rich:
        for i in range(7):
            a=pi*(1+i/6)
            with place(x,y,z+.874*h,a+pi*.5):
                beam('cream',(0,-r*.789,0),(0,-r*1.216,.073*h),r*.239,r*.36,4)
        rod('ledge',x,y,z+.864*h,.982*r,.013*h,12)
        rod('cream',x,y,z+.062*h,1.128*r,.01*h,12)

def leafball(x,y,z,r,shade=1,n=7):
    points=[]
    for j in range(5):
        a=j*pi/4
        for i in range(n):
            radius=r*R.uniform(.838,1.167)
            b=tau*(i+.33*(j%2))/n
            points.append((x+radius*cos(b)*max(.067,sin(a)),y+radius*sin(b)*max(.067,sin(a)),z-cos(a)*radius))
    fs=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(4) for i in range(n)]
    mesh('leaf',points,fs,shade,True)
def tree(x,y,h):
    with place(x,y,0,s=h):
        beam('brown',(0,0,0),(.03,.02,.714),.025,.013)
        for i in range(7):
            z=.416+i*.056
            a=i*2.399
            r=R.uniform(.13,.21)
            beam('brown',(.013,.01,z-.196),(r*cos(a),r*sin(a),z),.012,.003)
            leafball(r*cos(a),r*sin(a),z+.066,R.uniform(.167,.237),R.uniform(.55,1.15))
        leafball(.02,0,.892,.177,1.08)
        leafball(0,0,.621,.293,.8)
def orthodox(x,y,z,h):
    with place(x,y,z,s=h):
        rod('gilt',0,0,0,.031,1,7)
        for zz,r in [(.701,.286),(.889,.142)]:box('gilt',0,0,zz,r*2,.055,.067)
        beam('gilt',(-.173,0,.479),(.173,0,.324),.032,n=6)

def kazan():
    start('kazan')
    # Cathedral, north-facing portico, transept, drum and copper cupola
    box('sand',0,107,13.71,111,32,27.41)
    box('cream',0,102,13.567,36,68,27.08)
    for i in [-1,1]:
        box('cream',i*38,91.46,21.759,38,1.192,2.788)
        box('ivory',i*38,91.31,23.618,38,1.559,1.077)
        for j in range(8):
            x=i*(19+j*4.596)
            opening('shade',x,90.778,3.737,2.827,13.932)
            opening('window',x,90.757,4.417,2.328,12.919)
            arch('cream',x,90.536,16.396,1.36,.293,.36)
            box('ivory',x+2.32,90.778,11.284,.57,1.185,19.696)
        box('roof',i*37.89,107,27.596,36.89,32.15,.85)
    for x in [-12,-6,0,6,12]:
        opening('shade',x,67.887,4,3.91,7.56)
        opening('door',x,67.796,4,3.57,7.29)
        front('window',x,67.844,15.371,3.405,4.318)
        box('ivory',x,67.44,12.696,3.917,1.672,.55)
        if abs(x)==6:human(x,66.823,4,5.769,'bronze',1)
        for i in range(-1,2):box('brass',x+1.53*i,67.629,7.122,.179,.266,6.17)
    for i in range(9):box('rock',0,62-i*.646,1.367-i*.126,39-i*.166,15,2.746-i*.253)
    for i in range(6):
        column(-14.59+i*5.835,56,2.686,16.2,1.169,'cream',True)
    box('sand',0,62.12,21.151,34.77,14.9,4.57)
    for z,h in [(19.104,.731),(20.55,.29),(23.303,.847)]:
        box('ivory',0,54.884,z,35.22,1.121,h)
    pediment(0,54.293,23.789,35.425,6.28,17.332,'ivory','cream')
    for i in range(35):box('ledge',i-17,54.066,23.302,.406,.7,.56)
    printtext('Б Л А Г О С Л О В Е Н Ъ   Г Р Я Д Ы Й   В О   И М Я   Г О С П О Д Н Е',0,54.616,21.71,27.4,.616,'brass')
    with place(0,99):
        for r,z,h,m in [(17.22,26.8,2.782,'cream'),(16.81,29.52,1.264,'ivory'),(15,30.77,13.224,'sand'),(16.111,43.89,2.237,'cream'),(16.626,46.122,.689,'ivory'),(15.85,46.811,1.721,'cream')]:
            rod(m,0,0,z,r,h,40)
        for j in range(20):
            with place(a=j*tau/20):
                column(-2.255,-14.875,30.697,13.2,.546,'ivory')
                opening('darkglass',0,-15.025,31.613,2.63,10.996)
                for side in (-1,1):box('brass',side*.388,-15.11,36.781,.073,.225,10.197)
                for z in [33.441,36.331,39.274]:box('brass',0,-15.106,z,2.651,.218,.116)
                extrude('cream',[(-1.899,47.631),(1.899,47.631),(1.899,49.12),(0,51.118),(-1.899,49.12)],-15.282,-11.91)
                arch('ivory',0,-15.44,49.011,.86,.27,.39,n=6)
                opening('window',0,-15.379,47.558,1.73,2.292)
        dome=[(14.98,48.4),(14.406,51.3),(13.34,53.725),(11.64,56.107),(9.704,58.107),(6.834,60.223),(4.275,61.461),(3.076,61.851)]
        turn('lightroof',0,0,dome,40)
        for i in range(24):
            a=i*tau/24
            line('roof',[(r*cos(a),r*sin(a),z) for r,z in dome],.174)
        turn('roof',0,0,[(3.63,61.77),(3.95,62.22),(2.914,63.329),(2.167,64.22),(1.123,64.842)],24)
        bead('gilt',0,0,65.834,1.316,n=14)
        orthodox(0,0,66.41,5.2)
    # double arc of the 96-column colonnade
    def arc(a,k,side):return side*(79+k)*sin(a),(61+k)*cos(a)+4
    for side in (-1,1):
        a0=.224;a1=1.328
        for row in range(3):
            for i in range(16):
                a=a0+(a1-a0)*i/15
                x,y=arc(a,-6.53+6.53*row,side)
                column(x,y,1.59,17.33,1.063,'cream',not row)
        for i in range(20):
            a=a0-.023+(a1-a0+.05)*i/20
            b=a+(a1-a0+.05)/20+.001
            for z,h,d,m in [(0,1.59,9.21,'rock'),(18.9,1.2,8.35,'ivory'),(20.09,2.333,8.09,'sand'),(22.401,.624,8.805,'ivory'),(23.01,.687,8.564,'cream'),(25.449,.23,8.493,'ivory')]:
                poly=[arc(a,-d,side),arc(b,-d,side),arc(b,d,side),arc(a,d,side)]
                if side<0:poly.reverse()
                plan(m,poly,z,z+h)
            for j in range(5):
                x,y=arc(a+(b-a)*j/5,-7.814,side)
                if j:rod('cream',x,y,23.61,.156,1.874,6)
                else: box('ivory',x,y,24.53,.81,.81,2.109)
            x,y=arc((a+b)*.5,-8.193,side)
            bead('ledge',x,y,21.282,.447,n=6)
        with place(side*81,11):
            box('granite',0,0,.741,22.58,18.442,1.507)
            for i in range(4):
                for j in range(3):
                    column(i*5.76-8.64,j*6.645-6.645,1.506,17.464,1.141,'cream',j==0)
            for z,w,d,h,m in [(19.774,21.98,18.28,1.647,'cream'),(21.333,22.712,18.92,1.552,'sand'),
                (22.558,23.56,19.763,.977,'ivory'),(24.425,21.557,17.877,2.938,'cream'),(26.212,22.29,18.495,.778,'ivory')]:
                box(m,0,0,z,w,d,h)
            for i in range(21):
                box('ledge',i-10,-9.438,22,.489,1.038,.503)
                bead('sand',i-10,-8.94,24.585,.438,.339,R.uniform(.539,1.208),n=6)
    # parterre, reflecting fountain, monuments to Kutuzov and Barclay de Tolly
    box('paving',0,46,-.122,194,96,.279)
    for i in (-1,1):
        plan('grass',[(5,1.8),(67,1.8),(65,19),(45,38),(11,49),(5,30)] if i==1 else [(-5,30),(-11,49),(-45,38),(-65,19),(-67,1.8),(-5,1.8)],.049,.109)
        for j in range(9):
            x=14+(j%5)*10;y=11+j//5*12
            tree(i*x,y,R.uniform(5.683,9.456))
        for j in range(21):leafball(i*(10+j*2.983),4.056,.776,.942,.79,6)
        with place(i*41,2):
            for z,r,h,m in [(0,2.46,.42,'granite'),(.42,2.147,.62,'rock'),(1.04,1.821,.35,'granite'),(1.39,1.469,3.077,'granite'),(4.46,1.71,.447,'rock')]:
                box(m,0,0,z+h*.5,2*r,2*r,h)
            box('bronze',0,-1.546,2.899,2.277,.202,1.423)
            printtext('КУТУЗОВЪ' if i==1 else 'БАРКЛАЙ де ТОЛЛИ',0,-1.704,2.919,1.968,.259,'brass')
            human(0,0,4.924,4.539,'bronze',i)
    turn('granite',0,22,[(5.72,.06),(5.72,.59),(5.5,.76)],32)
    rod('teal',0,22,.75,5.407,.024,32)
    turn('rock',0,22,[(.96,.78),(.51,1.638),(1.996,1.91),(2.119,2.383)],18)
    return finish((182,0,0))

def arcadewall(m,r,b,z,y,d,top):
    # Wall over a true vaulted opening with a through arch.
    for side in (-1,1):
        for j in range(6):
            a=pi*.5*j/6;c=pi*.5*(j+1)/6
            x0=side*r*cos(a);x1=side*r*cos(c)
            ab=[(x0,z+b*sin(a)),(x1,z+b*sin(c)),(x1,top),(x0,top)]
            if side==1:ab.reverse()
            extrude(m,ab,y,y+d)
def arcade_bay(i,side=False):
    for k in range(2):
        z=.552+k*6.834
        box('shade',0,2.966,z+3.263,6.488,1.15,6.765)
        box('ledge',0,1.412,z-.251,6.504,4.292,.52)
        opening('door',0,2.345,z,3.98,5.574,1.112)
        opening('window' if (i+k)%3 else 'darkglass',0,2.301,z+.237,3.622,5.089,.863)
        for t in [-1,0,1]:
            box('bronze',1.398*t,2.266,z+2.291,.118,.121,4.354)
        box('brass',0,2.207,z+3.4,3.698,.144,.139)
        for sign in (-1,1):
            box('butter',sign*2.761,.099,z+3.168,1.026,1.269,6.86)
            box('ivory',sign*2.653,-.497,z+1.885,.413,.264,3.77)
            box('chalk',sign*2.669,-.565,z+3.698,.617,.463,.223)
            box('cream',sign*2.718,-.534,z+.316,.735,.461,.628)
        arcadewall('butter',2.274,1.79,z+3.686,-.49,1.347,z+6.483)
        arch('ivory',0,-.669,z+3.686,2.239,.191,.396,12,1.839)
        arch('cream',0,-.639,z+3.686,2.43,.107,.342,10,2.03)
        box('ivory',0,-.669,z+5.725,.489,.414,.634)
        if k:
            balustrade(0,-.512,z,4.73,.849,'black',.068,11)
        elif not side:
            box('brass',0,1.036,z+4.352,3.875,.121,.843)
            box('bronze',0,.949,z+4.352,3.754,.132,.737)
            # Tiny pattern of shop lightboxes in the deep arcade
            for j in range(8):front('sign',-.974+.277*j,.878,z+4.352,.166,.313)
    box('ivory',3.097,-.624,6.968,.757,.54,13.665)
    for z,h in [(1.078,.448),(6.951,.372),(13.39,.539)]:
        box('cream',3.097,-.642,z,1.07,.688,h)
    box('ivory',0,-.422,13.971,6.492,1.018,.307)
    box('honey',0,-.263,14.597,6.492,.798,.949)
    box('cream',0,-.487,15.151,6.491,1.413,.414)
    box('ivory',0,-.468,15.416,6.491,1.742,.236)
    balustrade(0,-.398,15.588,6.466,.953,'chalk',.153,15)
    box('cream',3.068,-.439,16.086,1.041,.96,1.082)
    box('copper',3.068,-.474,16.743,1.227,1.12,.241)
def gostiny():
    start('gostiny')
    box('butter',0,20.56,7.593,231.219,34.55,15.142)
    box('copper',0,20.56,15.384,232.271,35.28,.97)
    for i in [-1,1]:
        with place(i*12.98):
            for j in range(16):
                with place(i*(j+.5)*6.485):arcade_bay(j)
        with place(i*115.622,3.228+(0 if i>0 else 31.688),0,pi*.5*i):
            for j in range(5):
                with place((j+.5)*6.485):arcade_bay(j,True)
        box('cream',i*116.525,1.642,7.662,2.674,4.011,15.402)
        box('ivory',i*116.525,1.642,15.4,3.328,4.707,.98)
        box('copper',i*116.525,1.642,16.212,2.665,4.185,.855)
    box('butter',0,2.388,8.059,26.063,2.149,16.101)
    for j in range(-2,3):
        with place(j*5.037):
            opening('door',0,1.204,.32,4.045,11.5)
            opening('window',0,1.17,.54,3.721,10.977)
            for z in [4.858,6.538,8.074,9.288]:box('brass',0,1.1,z,3.765,.19,.172)
            for i in (-1,1):box('wire',i*.617,1.078,6.014,.147,.165,10.747)
    for j in range(6):column(5.024*(j-2.5),-1.0,.528,13.407,.818,'ivory',True)
    box('granite',0,-.479,.231,28.542,4.938,.519)
    box('rock',0,-2.496,.115,28.832,2.063,.226)
    box('cream',0,.142,15.108,27.714,5.719,2.47)
    box('ivory',0,-2.79,14.221,28.204,.751,.512)
    printtext('Б О Л Ь Ш О Й   Г О С Т И Н Ы Й   Д В О Р',0,-2.856,15.326,23.985,.715)
    box('butter',0,1.093,17.955,20.694,3.81,5.022)
    box('copper',0,1.093,20.612,20.995,3.977,.392)
    pediment(0,-3.085,16.349,28.54,5.012,8.251)
    for side in [-1,1]:
        for i in range(6):
            beam('ivory',(side*.127,-3.228,16.955),(side*(1.9+i*.507),-3.23,18.897-.34*i),.093,.165)
    bead('cream',0,-3.315,18.331,.976,.179,.722)
    return finish((-210,0,0))

def plain_window(x,y,z,w,h,m='glass',trim='ivory',arched=False):
    if arched:
        opening(trim,x,y-.038,z-.12,w+.31,h+.301,w*.5+.145,n=8)
        opening(m,x,y-.077,z,w,h,n=8)
        arch(trim,x,y-.22,z+h-w*.5,w*.5,.135,.256,n=8)
    else:
        front(trim,x,y-.027,z+h*.5,w+.37,h+.32)
        front(m,x,y-.053,z+h*.5,w,h)
    box(trim,x,y-.074,z-.167,w+.6,.349,.203)
    front(trim,x,y-.096,z+h*.5,.094,h)
    front(trim,x,y-.105,z+h*.71,w,.116)

def eliseev():
    start('eliseev')
    # Shop to the east of Malaya Sadovaya + adjoining portion of the theatre
    with place(-12.805,0):
        box('copperstone',0,17.74,11.67,21.36,35.71,23.34)
        box('ironstone',0,17.639,3.456,21.56,35.901,6.912)
        for z,h,m,d in [(7.168,.487,'slate',1.281),(19.36,.282,'ironstone',.728),(19.796,.401,'taupe',1.194),
            (22.918,.341,'ironstone',1.147),(23.375,.653,'taupe',1.678),(23.91,.512,'cream',1.031)]:
            box(m,0,17.27,z,21.29+d,35.63+d,h)
        for i in [-1,1]:
            with place(i*8.766):
                for j in range(10):box('ironstone',0,-.496,.359+.72*j,3.728,.596,.668)
                for j in range(22):front('ironstone',0,-.155,7.823+j*.523,3.657,.032)
                for k in (-1,1):
                    box('brass',k*.944,-.364,17.551,.099,.34,4.047)
                    bead('gilt',k*.944,-.428,15.468,.121,.137,.343,n=8)
                    scroll(k*.62,-.64,6.285,.451,'copper')
                box('slate',0,-.763,7.271,3.669,1.773,.583)
                box('taupe',0,-.988,7.68,3.49,1.674,.253)
                box('bronze',0,-1.364,7.969,2.284,1.132,.386)
                human(0,-1.272,8.165,4.99,'crown',i)
                if i==-1:human(-1.631,-1,8.237,4.74,'copper',1)
                bead('gilt',0,-1.321,13.933,.157)
                rod('brass',0,-1.328,13.146,.092,.751,6)
                box('taupe',0,-.213,24.101,1.941,1.98,2.051)
                turn('ironstone',0,-.218,[(1.049,25.094),(.548,25.591),(.467,28.626)],8)
                for j in range(10):
                    a=tau*j/10
                    bead('brass',.784*cos(a),-.226+.784*sin(a),26.37,.337,.365,.688,n=6)
                box('taupe',0,-.213,28.645,1.262,1.201,.369)
                bead('copper',0,-.211,29.178,.467,.467,.661,n=8)
        opening('black',0,-.287,7.378,13.897,11.596,3.074,28)
        arch('taupe',0,-.649,15.911,6.913,.463,.768,28,3.071)
        arch('brass',0,-.741,15.911,6.815,.138,.774,28,2.983)
        # Nine tall lancets glazed into the great arch
        for i in range(-4,5):
            x=1.473*i
            h=10.417-(i/4)**2*1.745
            opening('glass' if i%3 else 'pane',x,-.402,7.75,1.312,h)
            arch('brass',x,-.629,7.75+h-.661,.669,.074,.191,n=8)
            box('bronze',x,-.527,7.484+h*.5,.052,.149,h-.242)
            for k in (-1,1):
                box('brass',x+k*.707,-.522,7.201+h*.5,.083,.234,h+.093)
                rod('copper',x+k*.707,-.693,7.356,.087,1.612,6)
                bead('gilt',x+k*.707,-.69,8.989,.093,.132,.224,n=6)
            for j in range(3):box('bronze',x,-.546,9.483+2.381*j,1.359,.085,.062)
        balustrade(0,-.941,7.512,13.897,1.039,'crown',.067,18,True)
        box('copper',0,-.912,7.331,14.427,.909,.294)
        for j in range(-4,5):
            x=j*1.573
            box('bronze',x,-.419,3.551,1.564,.295,6.916)
            front('window',x,-.577,2.405,1.412,4.203)
            front('darkglass',x,-.583,5.664,1.297,1.861)
            for i in [-1,1]:
                box('brass',x+i*.746,-.654,3.515,.113,.455,6.746)
                scroll(x+i*.269,-.657,5.548,.294,'crown')
            bead('sign',x,-.72,6.225,.133,.121,.208,n=6)
            for a in range(4):
                bead(R.choice(['brick','honey','leaf','gilt']),x+R.uniform(-.581,.562),-.751,R.uniform(.52,1.47),.153,.14,.321,n=6)
        for j in range(-4,5):
            x=1.501*j
            plain_window(x,-.297,20.202,.807,2.446,'darkglass','taupe')
            box('ironstone',x,-.803,19.497,.158,1.028,.667)
            scroll(x,-.198,24.611,.654,'brass')
        box('copper',0,5.421,24.781,13.695,8.624,1.699)
        for j in range(5):
            with place(-10.716,3.448+j*6.645,0,-pi*.5):
                for k in range(3):
                    opening('glass',1.47*k-1.47,-.047,7.58,1.397,11.642)
                    arch('brass',1.47*k-1.47,-.25,18.471,.688,.1,.296)
                for k in (-1,1): box('bronze',k*.741,-.143,13.18,.076,.307,11.121)
                plain_window(0,-.246,.456,3.854,5.917,'window','bronze',True)
                for k in [-1,1]:plain_window(k*1.142,-.066,20.322,1.293,2.34,'glass','taupe')
        box('door',10.317,-1.015,4.549,1.834,1.546,5.837)
        box('sign',10.496,-1.813,5.317,2.393,.426,2.855)
        printtext('ТЕАТР',10.496,-2.083,5.411,2.09,.779,'brick')
    with place(10.764,.031):
        box('cream',0,12.136,10.229,25.354,24.271,20.458)
        for z,h in [(4.702,.506),(8.948,.347),(14.923,.308),(20.287,.677)]:
            box('ivory',0,-.213,z,25.667,.961,h)
        for j in range(-3,4):
            x=3.553*j
            for z,h in [(5.578,2.388),(10.296,3.474),(16.242,2.992)]:
                plain_window(x,0,z,1.688,h,'glass' if j%3 else 'window')
            box('ledge',x,-.275,14.035,2.424,.64,.319)
            box('ivory',x,-.376,14.319,2.69,.872,.147)
            box('door',x,-.079,2.147,3.411,.362,4.272)
            front('window',x,-.268,1.76,3.076,3.192)
            box('wire',x,-.326,1.764,.101,.156,3.202)
            if j in [-2,1]:
                box('bronze',x,-.417,3.936,7.594,.501,.91)
                printtext('КОФЕЙНЯ' if j==-2 else 'ПАССАЖЪ',x,-.703,3.955,5.682,.534)
    return finish((-380,0,0))

def sinew(points,m='bronze',n=9):
    # Tapered cross sections around the silhouette in the XZ plane.
    # (x,y,z,vertical radius,optional lateral radius).
    verts=[]
    for j,p in enumerate(points):
        x,y,z,r=p[:4]
        q=p[4] if len(p)>4 else r
        before=points[max(0,j-1)]
        after=points[min(len(points)-1,j+1)]
        angle=atan2(after[2]-before[2],after[0]-before[0])
        for i in range(n):
            t=tau*i/n
            verts.append((x-r*sin(t)*sin(angle),y+q*cos(t),z+r*sin(t)*cos(angle)))
    faces=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(points)-1) for i in range(n)]
    faces += [list(reversed(range(n))),list(range(len(verts)-n,len(verts)))]
    mesh(m,verts,faces,1,True)

def horse(pose):
    high=[.75,.019,.32,.13][pose]; b=[-.304,0,.052,-.15][pose]
    hips=-.804+b
    chest=.479+b-high*.566; z=2.317+high
    # hindquarters, barrel and withers
    sinew([(hips-.445,0,1.899,.085),(hips-.33,0,1.895,.377,.362),(hips,0,1.883,.544,.451),
        (hips+.231,0,1.881,.441,.437),(hips+.58,0,1.94+high*.275,.477,.457),
        (chest-.313,0,z-.243,.558,.462),(chest,0,z-.071,.597,.472),(chest+.273,0,z+.025,.499,.351),
        (chest+.446,0,z+.174,.214,.214)],n=14)
    # arched neck, brow and muzzle
    nx=chest+.395-high*.29;nz=z+1.089-high*.236
    sinew([(chest-.199,0,z-.106,.377,.362),(chest+.047,0,z+.204,.462,.33),
        (chest+.183,0,z+.521,.394,.268),(nx-.113,0,nz-.226,.312,.207),(nx+.066,0,nz+.012,.268,.192),
        (nx+.274,0,nz+.073,.199,.166),(nx+.402,0,nz-.013,.147,.162)],n=12)
    nose=(nx+.619,0,nz-.433+high*.513)
    bead('bronze',nx+.299,0,nz-.113,.224,.212,.233)
    sinew([(nx+.312,0,nz+.029,.189),(nx+.435,0,nz-.119+high*.126,.187,.142),
        (nx+.493,0,nz-.268+high*.303,.126),(*nose,.145),(nose[0]+.087,0,nose[2]-.073,.083)])
    for i in [-1,1]:
        beam('bronze',(nx+.219,i*.081,nz+.169),(nx+.178,i*.116,nz+.403),.071,.009)
        bead('black',nx+.437,.171*i,nz-.018,.049,.025,.042,n=7)
        bead('black',nose[0]+.023,i*.119,nose[2]+.023,.042,n=7)
        # rear legs
        heel=hips-.224+i*.185; foot=heel+.316+i*.13
        sinew([(hips-.109,i*.221,1.908,.28),(hips-.023,i*.274,1.731,.308,.241),
            (hips+.095,i*.283,1.437,.25,.185),(heel+.137,i*.27,1.063,.118),
            (heel,i*.267,.816,.114),(heel+.081,i*.269,.627,.072),
            (foot-.096,i*.245,.194,.079),(foot,i*.243,.096,.088)])
        bead('black',foot+.05,i*.251,.091,.156,.114,.091,n=8)
        # forelegs, flexed fetlocks and hooves
        lift=[.273,-.105,.411,.013][pose]
        knee=chest+1.026+i*.089
        height=z-.343+i*.212+lift
        toe=knee+(.451 if i==-1 or pose==0 else -.317)
        end=height-(.439 if pose!=3 else .761)
        sinew([(chest,i*.256,z+.184,.256,.218),(chest+.146,i*.274,z-.021,.221),
            (chest+.24,i*.285,z-.246,.188,.161),(chest+.591,i*.282,(height+z-.244)*.5,.128),
            (knee-.097,i*.285,height,.095),(knee,i*.279,height,.129),
            (knee+(toe-knee)*.395,i*.279,height+(end-height)*.406,.066),
            (toe,i*.285,end,.079),(toe+.047,i*.285,end-.087,.088)])
        beam('black',(toe+.043,i*.282,end-.042),(toe+.122,i*.282,end-.18),.077,.104,7)
        line('black',[(nose[0],i*.154,nose[2]),(nx+.347,i*.185,nz+.056),(nx+.198,i*.097,nz+.136)],.025)
    # windblown mane and tail
    for j in range(7):
        y=(j-3)*.039
        sinew([(hips-.354,y,1.949,.092),(hips-.706,y,1.937+j*.022,.095),
            (hips-.939,y,1.74+j*.026,.109),(hips-1.11,y,1.202+j*.066,.078),
            (hips-1.377+.053*j,y,.849+j*.052,.011)],n=6)
        root=nx+.078-.057*j
        sinew([(root,0,nz+.22-.065*j,.072),(root-.229,-.072,nz+.119-.075*j,.058),
            (root-.322,-.106,nz-.129-.106*j,.012)],n=6)
    return nose

def handler(pose,nose):
    x=[1.168,.557,.026,.148][pose]; y=[.587,-.608,.664,-.632][pose]; z=[.484,.584,1.118,1.214][pose]
    dx=[.074,-.327,.287,.119][pose]
    # clothed figure gripping the reins
    sinew([(x,y,z-.172,.115,.213),(x,y,z,.189,.226),(x+dx*.331,y,z+.243,.16,.194),
        (x+dx*.716,y,z+.478,.196,.254),(x+dx,y,z+.661,.177,.284),(x+dx,y,z+.762,.105,.139)])
    bead('bronze',x+dx+.044,y,z+.927,.159,.131,.206)
    bead('seam',x+dx-.007,y,z+1,.177,.152,.153,n=8)
    for i in [-1,1]:
        knee=x+(.467 if (i==1 or pose==1) else -.302)
        foot=x+[(-.441,.527),(-.579,-.421),(-.633,.661),(-.575,.672)][pose][int(i>0)]
        knee_z=[(.143,.518),(.126,.119),(.541,.536),(.601,.579)][pose][int(i>0)]
        sinew([(x,y+.131*i,z,.149),(x+.209*i,y+.134*i,(knee_z+z)*.5,.146),
            (knee,y+.15*i,knee_z,.095),((foot+knee)*.5,y+.141*i,knee_z*.581,.104),(foot,y+.121*i,.11,.064)])
        bead('bronze',foot+.059,y+.13*i,.074,.176,.087,.07,n=8)
        hand=(x+dx+.451,y+i*.201,z+.756+i*.244)
        sinew([(x+dx,y+i*.238,z+.632,.109),(x+dx+.27,y+i*.307,z+.601,.097),
            (x+dx+.388,y+i*.325,z+.741,.077),(*hand,.054)],n=7)
        bead('bronze',*hand,.076,n=7)
        line('bronze',[nose,(nose[0]-.178,y+i*.233,nose[2]-.481),hand],.023)
def horses():
    start('horses')
    for ix in [-1,1]:
        for iy in [-1,1]:
            pose=(0 if ix<0 else 2)+(1 if iy<0 else 0)
            with place(ix*16.45,iy*28,0,iy*pi*.5):
                box('slate',0,0,.221,4.804,2.983,.45)
                box('granite',0,0,1.518,4.51,2.747,2.325)
                box('copperstone',0,0,2.715,4.674,2.838,.194)
                box('granite',0,0,2.889,4.48,2.686,.201)
                box('bronze',0,0,3.126,4.042,2.038,.298)
                with place(0,0,3.266,s=.925):
                    nose=horse(pose)
                    handler(pose,nose)
    return finish((-493,0,0))

def facade(x,y,w,d,h,levels,n,m='cream',trim='ivory',arched=False):
    """Late classicist wings with projecting belt courses."""
    box(m,x,y+d/2,h/2,w,d,h)
    box('rock',x,y+d/2,.529,w+.145,d+.214,1.135)
    box('slateblue',x,y+d/2,h+.322,w+.42,d+.537,.647)
    for i in range(levels):
        z=i*h/levels
        box(trim,x,y-.161,z+h/levels-.311,w+.453,.776,.443)
        for j in range(n):
            x0=x+w*((j+.5)/n-.5)
            plain_window(x0,y,z+1.528,min(2.108,w/n*.56),.526*h/levels,
                        'window' if (i+j*2)%4==0 else 'glass',trim,arched and i==0)
            if i==levels-1 and j%4==0:box(trim,x0,y-.229,z+h/levels-.87,2.966,.604,.296)

def theatre():
    start('theatre')
    # Ostrovsky square. White Corinthian loggia and the Apollo quadriga.
    with place(0,98):
        box('butter',0,30,13.139,56.8,56.824,26.279)
        box('butter',0,28,15.701,34.109,56,31.406)
        box('roof',0,28,31.679,35.151,56.422,.622)
        box('butter',0,3.55,3.386,56.87,14.83,6.771)
        box('granite',0,-3.873,.527,57.164,.378,1.15)
        for i in range(9):box('sand',0,-3.884,1.073+.578*i,56.954,.144,.082)
        for i in [-1,1]:
            x=i*23.056
            box('butter',x,-.531,15.589,10.715,6.65,18.678)
            opening('shade',x,-3.913,7.691,3.132,6.114)
            human(x,-4.243,7.731,4.608,'ivory',i)
            box('cream',x,-4.062,7.418,3.833,.914,.594)
            box('ivory',x,-4.151,20.71,10.77,.715,1.857)
            for j in range(8):bead('cream',x+(j-3.5)*1.15,-4.511,20.688,.51,.28,.477,n=6)
        for z,h,m,d in [(6.885,.543,'ivory',1.31),(7.305,.373,'cream',.9),(22.295,1.189,'ivory',1.95),(23.088,.559,'cream',2.073)]:
            box(m,0,-4.058,z,57.219,d,h)
        for i in range(-2,3):
            x=i*11.87
            box('door',x,-3.973,2.743,3.041,.435,5.454)
            front('darkglass',x,-4.222,3.043,2.447,4.489)
            box('wire',x,-4.294,3.045,.141,.161,4.528)
            box('ivory',x,-4.065,5.889,3.644,.965,.479)
            bead('sign',x,-4.612,6.182,.232,n=7)
        for i in range(-3,4):
            x=i*5.282
            plain_window(x,0,8.045,2.561,6.514,'window','ivory',True)
            plain_window(x,0,16.832,1.643,2.424)
        for i in range(6):column(5.291*(i-2.5),-3.282,7.497,14.408,.968,'chalk',True)
        box('cream',0,-2.337,21.058,34.807,5.095,2.514)
        pediment(0,-5.576,23.614,35.106,3.813,6.523,'ivory','butter')
        for side in (-1,1):
            bead('chalk',side*4.68,-5.715,24.795,2.289,.272,.576)
            scroll(side*2.846,-5.852,24.817,.614,'ivory')
        box('butter',0,-1.379,28.234,33.304,3.559,5.094)
        box('ivory',0,-1.923,28.351,33.683,5.659,.715)
        box('cream',0,-2.313,30.284,34.437,5.957,.924)
        for j in range(19):box('ivory',(j-9)*1.715,-4.682,29.153,.594,.716,.996)
        box('slate',0,-5.4,27.596,10.752,5.577,1.577)
        for j in range(4):
            with place((j-1.5)*2.293,-5.116,28.419,-pi*.5+(j-1.5)*.177,s=1.316):horse(3)
        human(0,-4.626,29.038,5.548,'bronze',1)
        for i in [-1,1]:
            beam('bronze',(i*.353,-4.941,32.988),(i*1.737,-5.357,34.347),.176,.108)
    # Tiered monument of Catherine II
    with place(0,42):
        for r,z,h,m in [(8.319,0,.309,'granite'),(7.718,.302,.348,'rock'),(7.058,.649,.394,'rock'),
            (6.333,1.034,.374,'granite'),(5.624,1.405,.754,'granite'),(5.917,2.113,.503,'rock'),
            (4.39,2.597,3.174,'granite'),(4.708,5.737,.332,'rock'),(3.399,6.069,.487,'granite')]:
            rod(m,0,0,z,r,h,32)
        turn('granite',0,0,[(3.101,6.506),(2.6,7.249),(2.067,10.155),(2.34,10.547)],24)
        human(0,0,10.531,4.579,'bronze',-1)
        for i in range(9):
            with place(a=i*tau/9):
                human(0,-4.614,2.613,2.898,'bronze',i%3-1)
                bead('bronze',0,-2.967,7.076,.466,.281,.48,n=8)
        balustrade(0,-8.981,.134,18.425,1.16,'black',.057,35)
    box('paving',0,45,-.03,128.917,102,.127)
    for i in (-1,1):
        for j in range(2):
            box('grass',i*32.5,23+j*46,.107,44.831,39,.117)
            for q in range(9):
                tree(i*R.uniform(15,49),R.uniform(7,39)+j*46,R.uniform(7.9,14.831))
            for q in range(10):leafball(i*11.98,5+j*46+3.893*q,1.256,1.557,.77,7)
        for q in range(7):
            x=i*(10+q*7.42)
            balustrade(x,1.226,0,7.335,1.774,'bronze',.069,16)
            rod('black',x+i*3.679,1.226,0,.173,2.131,7)
            bead('brass',x+i*3.679,1.226,2.174,.194,n=6)
        facade(55.681*i,79,20.507,39,19.65,3,5,'honey')
    return finish((-630,0,0))

def anichkov():
    start('anichkov')
    # Cabinet building on the Fontanka end; service wing on Nevsky.
    with place(-82.323,0):
        facade(0,1.682,67.835,38.104,17.933,3,17,'cream')
        for side in [-1,1]:
            with place(side*25.075):
                box('cream',0,1.283,8.945,17.807,2.525,17.882)
                for i in range(4):column((i-1.5)*4.125,-.33,1.044,15.753,.693,'ivory')
                for i in range(-1,2):
                    plain_window(4.04*i,0,1.644,2.104,6.642,'window','ivory',True)
                    plain_window(4.04*i,0,9.411,2.104,4.318,'glass')
                pediment(0,-1.417,17.821,18.19,3.62,4.558)
        with place(-33.949,38.301,0,-pi/2):
            for i in range(9):
                x=(i+.5)*4.019
                for j in range(3):plain_window(x,0,1.661+j*5.918,1.807,3.098)
                box('ivory',x,0,17.408,4.018,.811,.519)
        for i in range(-3,4):
            arch('ivory',i*3.966,1.429,5.301,1.417,.135,.45,b=.576)
        box('ironstone',0,1.527,.697,34.348,.542,1.421)
        box('door',0,1.017,2.428,3.105,1.244,4.918)
        front('window',0,.369,2.422,2.706,4.117)
        box('bronze',0,.252,2.422,.139,.312,4.11)
    # Garden front, palace's three tall Renaissance windows and pediment
    with place(8.551,54):
        facade(0,.746,90.23,31.9,21.418,3,23,'cream')
        box('cream',0,0,10.804,17.517,2.498,21.606)
        for j in [-1,0,1]:
            plain_window(j*4.763,-1.254,.4,3.529,8.676,'darkglass','ivory',True)
            plain_window(j*4.763,-1.254,10.276,3.529,8.082,'window','ivory')
        for j in range(4):
            column((j-1.5)*4.771,-1.837,.142,9.76,.431,'ivory')
            column((j-1.5)*4.771,-1.731,10.069,10.307,.423,'ivory')
        box('ivory',0,-1.731,9.847,17.916,1.767,.521)
        pediment(0,-2.714,20.926,19.419,4.041,6.577)
        for i in [-1,1]:facade(i*40.123,-25.464,13.419,28.713,22.017,3,3,'cream')
    # Wrought iron enclosure, garden and gates
    box('grass',34.007,29.957,.043,165.259,56.391,.095)
    for j in range(37):
        x=-45.214+j*4.436
        box('granite',x,0,.321,4.473,.585,.646)
        balustrade(x,0,.618,4.439,2.446,'black',.058,11)
        box('rock',x+2.203,0,1.755,.343,.464,3.607)
        bead('bronze',x+2.203,0,3.722,.206,n=7)
        if j%2==0:
            tree(x,8.33+R.uniform(-2,5),R.uniform(7.286,12.442))
            tree(x+1.69,23+R.uniform(-3,6),R.uniform(7.5,13.845))
        leafball(x,3.17,1.494,1.734,.8,6)
    with place(103.431,0):
        box('honey',0,10.27,8.377,26.427,20.546,16.754)
        for i in range(5):
            plain_window(4.453*(i-2),-.159,1.133,2.777,6.211,'glass','ivory',True)
            front('chalk',4.453*(i-2),-.224,11.601,2.154,3.749)
        for i in range(6):column((i-2.5)*4.426,-.744,.487,13.247,.622,'ivory',True)
        box('ivory',0,-.644,13.941,27.159,2.596,.583)
        box('cream',0,-.673,15.644,27.576,2.954,.491)
        for i in [-1,1]:human(i*10.381,-.915,15.933,3.469,'chalk',i)
        pediment(0,-1.969,15.957,22.179,3.948,7.896)
    return finish((-860,0,0))

def clocktower(x,y,z):
    # The enamel clock faces north, over the station entrance.
    box('cream',x,y,z,8.35,8.29,18.652)
    for i in range(4):
        with place(x,y,z,i*pi/2):
            for side in (-1,1):
                for a in range(2):
                    column(side*3.998,-3.937,-8.544+a*9.017,8.293,.474,'chalk',a==1)
            plain_window(0,-4.186,-7.199,2.447,4.683,'darkglass','ivory')
            pediment(0,-4.722,-2.208,3.717,1.065,.822,'ivory','cream')
            beam('bronze',(0,-4.189,4.577),(0,-4.351,4.577),2.289,n=28)
            beam('ivory',(0,-4.355,4.577),(0,-4.421,4.577),2.149,n=28)
            for j in range(12):
                a=tau*j/12
                beam('black',(1.663*cos(a),-4.47,4.577+1.663*sin(a)),(2.061*cos(a),-4.47,4.577+2.061*sin(a)),.067,n=5)
            beam('black',(0,-4.503,4.577),(.833,-4.503,5.577),.104,n=5)
            beam('black',(0,-4.503,4.577),(-1.509,-4.503,4.133),.079,n=5)
            bead('brass',0,-4.621,4.577,.166,n=7)
            for j in range(7):
                box('ivory',(j-3)*1.246,-4.356,8.225,.499,.992,.678)
    for level in [-9.095,-.194,9.015]:
        box('chalk',x,y,z+level,9.779,9.782,.653)
        box('ivory',x,y,z+level+.496,10.123,10.143,.357)
    with place(x,y,z,pi/4):
        turn('slateblue',0,0,[(6.947,9.647),(5.964,10.072),(3.144,12.611),(1.428,13.145)],4,smooth=False)
        rod('brass',0,0,13.153,.214,1.963,7)
        bead('gilt',0,0,15.419,.619,n=8)
def station():
    start('station')
    # Symmetric Neorenaissance central façade by Konstantin Thon
    box('cream',0,16.894,11.616,102.511,33.78,23.243)
    box('rock',0,16.894,.923,102.923,33.992,1.868)
    box('slateblue',0,16.894,23.566,103.103,34.705,.768)
    for i in range(-5,6):
        x=i*9.089
        with place(x):
            if abs(i)==5:
                opening('black',0,-.116,0,7.743,11.564,3.311)
                opening('darkglass',0,-.138,.08,6.826,10.33,2.961)
                arch('ivory',0,-.595,8.25,3.851,.32,.566,b=3.339)
            else:
                opening('ivory',0,-.116,1.71,7.615,10.289,3.456)
                opening('sand',0,-.137,2.046,6.922,9.538,3.265)
                arch('chalk',0,-.496,8.237,3.443,.388,.659,12,b=3.171)
                beam('chalk',(0,-.147,10.141),(0,-.547,10.141),.841,n=12)
                beam('teal',(0,-.567,10.141),(0,-.694,10.141),.591,n=12)
                for side in (-1,1):
                    plain_window(side*1.562,-.188,1.919,2.638,7.648,'window' if i%2 else 'darkglass','ivory',True)
                    if abs(i)<=1:
                        box('door',side*1.548,-.391,2.178,2.818,.391,4.313)
                        front('teal',side*1.548,-.603,2.244,2.327,3.568)
                        box('brass',side*1.548,-.658,2.203,.163,.165,3.927)
                column(0,-.482,1.651,6.319,.248,'ivory')
            for side in (-1,1):
                plain_window(side*1.474,-.187,14.321,2.327,4.794,'glass' if i%3 else 'window','chalk')
            box('ivory',0,-.227,19.666,5.991,.751,.446)
            box('chalk',0,-.219,13.681,6.147,.804,.481)
            for z,h,m,d in [(12.003,.768,'cream',1.731),(12.715,.796,'ivory',2.137),
                (20.636,.423,'ivory',1.644),(21.179,.665,'cream',1.924),(22.113,.622,'ivory',2.312)]:
                box(m,0,-.231,z,9.162,d,h)
        for k in range(1 if i<5 else 2):
            x0=x+(k-.5)*9.089
            column(x0,-.696,1.156,10.586,.707,'chalk',True)
            column(x0,-.696,13.041,7.636,.552,'ivory',True)
            box('cream',x0,-.53,.61,1.914,1.839,1.211)
            box('ivory',x0,-.457,22.733,2.231,2.143,1.89)
            box('chalk',x0,-.404,23.86,2.744,2.436,.477)
    for side in (-1,1):
        # Recessed flanking pavilions
        facade(side*64.434,3.079,26.759,30.493,21.208,3,7,'honey',arched=True)
        for x in [51.998,76.826]:
            box('ivory',side*x,3.066,10.698,1.561,1.034,21.329)
        box('bronze',side*25.39,-.93,24.374,40.821,.437,.233)
        printtext('М О С К О В С К И Й' if side==-1 else 'В   О   К   З   А   Л',25.337*side,-.96,25.435,38.838,1.813,'sign',.13)
    for i in range(4):
        box('granite',0,-1.331-.565*i,(4-i)*.112,35.799+1.085*i,2.109,(4-i)*.224)
    clocktower(0,3.193,32.019)
    box('paving',0,4.261,-.104,159.204,44.216,.256)
    for i in range(-7,8):
        if abs(i)<2:continue
        x=i*8.829
        rod('rock',x,-8.051,.105,1.531,.816,10)
        for j in range(6):leafball(x+cos(tau*j/6),-8.051+sin(tau*j/6),1.122,.511,.963,5)
    return finish((-1135,0,0))
def obelisk():
    start('obelisk')
    # Hero City obelisk, five-sided granite shaft with gilded star
    with place(0,5):
        rod('paving',0,0,.026,13.19,.139,36)
        for z,r,h in [(0,9.107,.351),(.35,8.639,.318),(.668,8.093,.329),(.996,7.433,.339),(1.333,6.973,.395),(1.728,6.512,.265)]:
            rod('granite',0,0,z,r,h,32)
        with place(a=-pi/10):
            turn('granite',0,0,[(4.176,1.967),(3.983,3.656),(3.121,5.167),(1.159,33.176),(.135,35.935)],5,smooth=False)
            turn('brass',0,0,[(3.574,4.953),(3.434,5.314),(3.161,5.996)],5,smooth=False)
            for i in range(5):
                with place(a=tau*i/5+pi/10):
                    front('bronze',0,-3.318,3.355,3.253,1.364)
                    for j in [-1,0,1]:
                        human(j*.718,-3.363,2.759,1.178,'bronze',j)
        for side in [0,pi]:
            with place(a=side):
                for j in range(5):
                    a=tau*j/5
                    p=(0,-.47,35.994)
                    b=(2.169*sin(a),0,35.994+2.169*cos(a))
                    c=(.934*sin(a+pi/5),0,35.994+.934*cos(a+pi/5))
                    d=(.934*sin(a-pi/5),0,35.994+.934*cos(a-pi/5))
                    mesh('gilt',[p,b,c,d],[(0,2,1),(0,1,3)])
        box('granite',0,-2.962,6.477,3.214,.319,.738)
        printtext('ЛЕНИНГРАД',0,-3.138,6.461,2.964,.419,'gilt')
    facade(0,64,96.8,28.611,21.117,4,23,'honey')
    for i in [-1,1]:
        for j in range(6):tree(i*(16.545+j*5.463),47.392+R.uniform(-2,3),R.uniform(6.579,10.497))
    return finish((-1300,0,0))

def bulb(x,y,z,r,pattern=0):
    # Profiles and spiral enamel panels of the Church on Spilled Blood
    with place(x,y,z,s=r):
        layers=[(.721,0),(.86,.117),(.963,.348),(1,.598),(.966,.84),(.846,1.076),(.635,1.282),(.339,1.476),(.111,1.786),(.043,1.951)]
        if pattern:
            n=24
            mats=[('blue','copper','gilt','bluegreen'),('bluegreen','ivory','blue','gilt'),('gilt','blue','bluegreen','blue')]
            for j in range(len(layers)-1):
                for i in range(n):
                    vs=[]
                    for u,v in [(i,j),(i+1,j),(i+1,j+1),(i,j+1)]:
                        d,h=layers[v]
                        a=(u+.641*v)*tau/n
                        vs.append((cos(a)*d,sin(a)*d,h))
                    c=Vector((0,0,0))
                    for p in vs:c+=Vector(p)*.25
                    vs.append((c[0]*1.093,c[1]*1.093,c[2]))
                    idx=(i if pattern==1 else i+(j%2)*2)%4
                    mesh(mats[pattern-1][idx],vs,[(a,(a+1)%4,4) for a in range(4)])
        else:turn('gilt',0,0,layers,28)
        bead('gilt',0,0,1.934,.113,n=8)
        orthodox(0,0,1.994,.931)
def drum(x,y,z,r,h,m='brick',n=12):
    with place(x,y,z):
        rod(m,0,0,0,r,h,n*2)
        rod('cream',0,0,h*.043,r*1.061,.064*h,n*2)
        rod('brass',0,0,h*.928,1.043*r,.074*h,n*2)
        rod('ivory',0,0,h*.893,r*1.079,.044*h,n*2)
        for i in range(n):
            with place(a=i*tau/n):
                w=4.316*r/n
                opening('darkglass',0,-r*1.011,.168*h,w,.684*h,n=6)
                arch('cream',0,-r*1.041,.852*h-w*.5,w*.5,.162,r*.111,6)
                for side in (-1,1):
                    box('cream',side*w*.597,-r,.454*h,w*.121,r*.177,.566*h)
def saviour():
    start('saviour')
    box('rock',0,5,-.211,149,81,.511)
    box('brick',0,15,13,39,30,26)
    for i in range(-4,5):
        x=i*4.174
        plain_window(x,0,4.244,2.127,5.63,'darkglass','cream',True)
        plain_window(x,0,14.286,2.436,5.246,'darkglass','ivory',True)
        box('cream',x+2.033,0,14.067,.355,.79,22.641)
        pediment(x,-.479,19.907,3.686,2.14,.988,'cream','brick')
    for z in [1.459,10.879,12.631,23.707,24.618]:
        box('cream',0,14.916,z,40.31,31.371,.617)
    for i in [-1,1]:
        x=i*13.612
        box('brick',x,12.561,18.963,12.756,22.254,23.324)
        for j in range(2):
            h=36.521+j*1.829
            rod('brick',x,8+j*15,21,5.433,h-21,16)
            for k in range(8):
                with place(x,8+j*15,0,tau*k/8):
                    opening('blue',0,-5.452,h-5.676,3.344,4.529,n=6)
                    arch('ivory',0,-5.601,h-2.805,1.687,.387,.741,n=6)
            rod('brass',x,8+j*15,h-.475,5.682,.634,16)
            drum(x,8+j*15,h,4.337,7.823)
            bulb(x,8+j*15,h+7.748,5.307,1+(i+j+1)%3)
    # central mosaic gable, tent and flanking bell tower
    for m,y,r in [('cream',-1.446,9.931),('brick',-1.668,8.874),('gilt',-1.932,7.477),('blue',-2.137,6.929)]:
        opening(m,0,y,24.851,r*2,r+.481,r)
    human(0,-2.523,25.137,5.791,'brass',1)
    rod('brick',0,15,25.613,10.641,14.335,8)
    drum(0,15,39.86,8.957,11.148,n=8)
    turn('bluegreen',0,15,[(8.916,50.928),(2.931,63.076)],8,smooth=False)
    for j in range(8):
        with place(0,15,0,j*pi/4):
            beam('brass',(0,-8.219,50.619),(0,-2.822,63.113),.177)
            pediment(0,-8.419,50.872,5.728,3.309,3.814,'brass','blue')
    drum(0,15,62.857,3.023,5.294,n=8)
    bulb(0,15,68.063,4.639,1)
    with place(-24.765,10):
        box('brick',0,0,13.068,14.535,14.471,26.136)
        for q in range(3):
            box('cream',0,0,5.336+q*7.782,15.419,15.171,.98)
            for i in [-1,1]:front('blue',3.481*i,-7.311,8.65+q*7.782,4.938,5.432)
        rod('brick',0,0,24.624,8.098,12.622,8)
        for i in range(8):
            with place(a=i*pi/4):
                opening('darkglass',0,-8.035,27.063,4.286,10.821)
                arch('cream',0,-8.329,35.719,2.143,.427,1.138)
        drum(0,0,37.061,5.802,9.697)
        bulb(0,0,46.725,6.287)
    # Low banks fill out the distant silhouette when seen across the canal.
    for i in [-1,1]:
        facade(i*56.392,8.275,39.13,32.35,20.208,4,9,'sand')
        for q in range(6):tree(i*(34.746+6.516*q),-3.432,R.uniform(6.582,13.849))
    return finish((-1480,0,0))
def admiralty():
    start('admiralty')
    box('paving',0,14,-.146,301,126,.36)
    for i in (-1,1):
        facade(i*78.527,2.192,120.811,32.916,17.988,3,31,'honey')
        box('grass',i*58.715,-24,.059,84.844,45.815,.132)
        for j in range(13):
            tree(i*(17+j*6.324),-31.047+R.uniform(-6,6),R.uniform(8.542,14.735))
        for q in range(5):leafball(i*14.971,-6.173*q,1.309,1.747,.77)
    box('butter',0,12.015,10.687,36.614,24.135,21.36)
    opening('shade',0,-.17,.03,14.49,12.387,7.215)
    opening('bronze',0,-.216,.1,12.638,11.482,6.319)
    arch('cream',0,-.446,5.171,7.242,.551,.529,18)
    for i in range(13):
        a=pi*(i+.5)/13
        bead('ivory',7.656*cos(a),-.718,5.171+7.656*sin(a),.391,.291,.428,n=6)
    for i in [-1,1]:
        opening('sand',i*11.917,-.19,1.096,4.833,9.807)
        human(i*11.917,-1.159,.997,8.464,'ivory',-i)
        box('rock',i*11.917,-.348,.631,5.306,3.554,1.397)
        for j in range(4):bead('cream',i*(2.43+j*2.519),-.396,14.319,.992,.357,.773,n=7)
    for w,z,h in [(37.498,16.734,1.058),(39.835,18.348,.978),(34.264,21.872,1.126)]:
        box('ivory',0,11.807,z,w,27.071,h)
    box('butter',0,11.819,26.935,12.846,13.359,13.27)
    for i in range(4):
        with place(0,11.819,0,i*pi/2):
            for j in range(6):
                column((j-2.5)*3.207,-8.017,22.433,10.306,.643,'ivory',True)
                if j<5:plain_window((j-2)*3.206,-6.678,23.403,1.466,7.362,'darkglass')
            for j in range(5):human((j-2)*3.759,-7.902,36.459,2.514,'chalk',j%3-1)
    for z,w,h,m in [(33.186,19.782,1.281,'cream'),(34.613,20.207,1.687,'butter'),(36.127,21.681,1.393,'ivory')]:
        box(m,0,11.819,z,w,w,h)
    turn('gilt',0,11.819,[(8.284,36.449),(7.555,38.276),(5.714,39.907),(3.675,40.881)],24)
    drum(0,11.819,40.863,3.506,4.336,'cream',8)
    turn('gilt',0,11.819,[(4.054,45.086),(4.343,45.711),(3.103,46.337),(.241,70.235)],18)
    bead('gilt',0,11.819,70.763,.722,n=10)
    rod('gilt',0,11.819,70.963,.113,2.569,6)
    # Ship-shaped weather vane
    extrude('gilt',[(-1.276,72.376),(1.634,72.376),(2.013,72.912),(-1.791,72.912)],11.745,11.926)
    for j in [-1,0,1]:
        x=j*1.217
        box('gilt',x,11.818,73.282,.751,.173,.601)
        rod('gilt',x,11.818,72.801,.062,1.269,6)
    return finish((-1740,0,0))

def lavra():
    start('lavra')
    color('coral','c67761')
    box('paving',0,71.142,-.11,284,264,.328)
    with place(-14,-63):
        # Bronze monument to Alexander Nevsky in the square, granite pedestal
        for z,r,h in [(0,13.858,.174),(.173,12.891,.219),(.391,11.876,.229),(.619,10.784,.295),(.913,9.779,.343)]:
            rod('rock',0,0,z,r,h,40)
        box('granite',0,0,1.677,5.972,8.605,1.0)
        box('granite',0,0,3.737,4.393,7.785,3.393)
        box('bronze',0,0,5.514,4.624,8.026,.35)
        printtext('АЛЕКСАНДР',0,-3.956,4.163,3.418,.457,'gilt')
        printtext('НЕВСКИЙ',0,-3.956,3.531,2.978,.457,'gilt')
        with place(0,0,5.694,-pi*.375,s=1.526):
            horse(3)
            with place(-.273,0,2.107,pi/2):
                human(0,0,0,2.064,'bronze',-1)
                turn('bronze',0,0,[(.214,1.949),(.176,2.138),(.021,2.299)],12)
                for side in (-1,1):
                    sinew([(0,side*.174,.898,.167),(.016,side*.561,.54,.159),(.294,side*.575,.014,.137),(.122,side*.552,-.517,.095)])
                beam('bronze',(.191,-.052,1.4),(.879,-.454,1.697),.104,.057)
                beam('bronze',(-.201,.069,1.318),(-.841,.327,1.621),.104,.057)
    # Gateway Church of Our Lady of All Who Sorrow
    box('coral',0,6.493,7.878,20.475,12.906,15.756)
    opening('bronze',0,-.013,.09,7.561,8.71)
    opening('darkglass',0,-.075,.311,6.837,7.994)
    arch('ivory',0,-.364,4.983,3.771,.283,.544,14)
    for i in [-1,1]:
        box('ivory',4.006*i,-.063,2.54,.494,.648,5.052)
        for q in range(2):
            x=i*(5.369+3.478*q)
            column(x,-.714,.304,13.774,.726,'ivory',True)
        plain_window(7.135*i,0,4.4,1.928,4.075,'darkglass','ivory',True)
        plain_window(7.135*i,0,9.803,1.928,2.416,'window','ivory')
    for z in [8.942,14.092,15.32]:
        box('ivory',0,-.213,z,21.619,1.325,.651)
    pediment(0,-1.993,15.766,22.341,3.462,16.323,'ivory','coral')
    drum(0,6.315,18.109,6.115,6.839,'coral')
    turn('slateblue',0,6.315,[(6.443,24.758),(6.331,25.909),(5.441,28.176),(3.445,29.921),(1.133,30.493)],20)
    rod('brass',0,6.315,30.416,1.161,1.136,10)
    orthodox(0,6.315,31.552,3.443)
    for i in [-1,1]:
        facade(i*23.389,3.388,26.596,10.067,10.441,2,6,'coral',arched=True)
        for j in range(10):
            x=i*(39.223+j*5.511)
            balustrade(x,4.144,.423,5.58,2.314,'black',.073,11)
            box('ivory',x+i*2.559,4.144,1.877,.662,.689,3.678)
            box('rock',x,4.122,.273,5.518,.725,.594)
            tree(x,10.225+R.uniform(-2,4),R.uniform(9.735,15.533))
            if j%2==0:tree(x+2,20.921,R.uniform(14.638,19.746))
        box('grass',i*58.763,67.18,.117,94.233,121.389,.127)
    # Distant Trinity cathedral and monastic wings
    with place(34.1,102):
        box('butter',0,26,13.973,58.081,46.469,27.946)
        for i in [-1,1]:
            facade(i*54.881,7.482,56.479,19.481,15.743,3,13,'coral')
            x=i*22.684
            box('butter',x,4.472,19.771,11.473,10.826,39.542)
            plain_window(x,-.998,25.137,4.241,9.731,'darkglass','chalk',True)
            for k in [-1,1]:column(x+k*4.477,-1.207,20.581,17.428,.856,'ivory')
            box('ivory',x,4.327,38.729,12.377,12.217,.879)
            drum(x,4.472,39.311,5.644,8.069,'butter',8)
            turn('lightroof',x,4.472,[(5.771,47.26),(5.308,49.066),(3.168,51.439),(.98,52.212)],16)
            orthodox(x,4.472,52.188,4.008)
        for j in range(6):column(5.15*(j-2.5),-.662,1.08,19.238,1.036,'chalk')
        pediment(0,-1.895,20.246,33.682,6.136,8.085)
        drum(0,16.45,27.258,12.646,14.284,'butter',16)
        turn('lightroof',0,16.45,[(13.147,41.146),(12.343,44.221),(9.928,49.984),(6.216,52.989),(3.364,54.178)],28)
        drum(0,16.45,54.158,3.229,4.716,'cream',8)
        bulb(0,16.45,58.862,2.529)
    return finish((-2040,0,0))

def save_gallery():
    # Keep one named object per place. All façades face -Y in the source.
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active=bpy.data.objects['singer']
    bpy.context.view_layer.objects.active.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view=area.spaces.active
                view.shading.color_type='VERTEX'
                view.shading.light='STUDIO'
                view.shading.show_cavity=True
                view.region_3d.view_distance=72.0
                view.region_3d.view_location=(0,8,15)
                view.region_3d.view_rotation=Vector((-1,1.56,-.366)).to_track_quat('-Z','Y')
                view.clip_end=4000
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/'landmarks.blend'),compress=True)

if __name__ == '__main__':
    models=[singer,kazan,gostiny,eliseev,horses,theatre,anichkov,station,obelisk,saviour,admiralty,lavra]
    requested=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for model in models:
        if not requested or model.__name__ in requested:model()
    if not requested:save_gallery()
