"""Rebuild all three Blender vehicles. Metric axes below use the Godot convention."""
import bpy, json, math, sys
from pathlib import Path
from mathutils import Vector as V, Matrix
from math import sin,cos,pi,radians,sqrt
ROOT=Path(__file__).resolve().parents[1]
UV=json.loads((ROOT/'art/buses_atlas.json').read_text())
X,Y,Z=V((1,0,0)),V((0,1,0)),V((0,0,1))
I=Matrix.Identity(3)
def Rx(a):return Matrix.Rotation(a,3,'X')
def Ry(a):return Matrix.Rotation(a,3,'Y')
def Rz(a):return Matrix.Rotation(a,3,'Z')
def blender(p): return p[0],-p[2],p[1]
def rgb(code):
    return [((int(code[i:i+2],16)/255+.055)/1.055)**2.4 for i in [0,2,4]]
def material(name,col,rough=.52,metal=0.,alpha=1.,emit=0.,decal=False):
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    m.diffuse_color=(*rgb(col),alpha)
    m.use_backface_culling=alpha==1.
    node=m.node_tree.nodes.get('Principled BSDF')
    p=node.inputs
    p['Base Color'].default_value=m.diffuse_color
    p['Metallic'].default_value=metal
    p['Roughness'].default_value=rough
    p['Alpha'].default_value=alpha
    if emit:
        p['Emission Color'].default_value=m.diffuse_color
        p['Emission Strength'].default_value=emit
    if alpha<1:
        m.surface_render_method='BLENDED'
    if decal:
        t=m.node_tree.nodes.new('ShaderNodeTexImage')
        t.image=tex
        t.location=(-360,80)
        m.node_tree.links.new(t.outputs[0],p['Base Color'])
        if emit: m.node_tree.links.new(t.outputs[0],p['Emission Color'])
    return m
class Part:
    def __init__(self,name,center=(0,0,0),parent=None):
        global P
        self.name=name
        self.parent=parent
        self.center=V(center)
        self.pts=[]
        self.faces=[]
        self.slot=[]
        self.mats=[]
        self.uv=[]
        self.smooth=[]
        P=self
        parts.append(self)
    def verts(self,pts):
        b=len(self.pts)
        self.pts.extend(blender(V(p)-self.center) for p in pts)
        return b
    def face(self,mat,indices,s=False,uv=None):
        if mat not in self.mats:self.mats.append(mat)
        self.slot.append(self.mats.index(mat))
        self.faces.append(indices)
        self.uv.extend(uv or [(0,0)]*len(indices))
        self.smooth.append(s)
    def use(self):
        global P
        P=self
    def finish(self):
        mesh=None
        if self.pts:
            mesh=bpy.data.meshes.new(self.name)
            mesh.from_pydata(self.pts,[],self.faces)
            for m in self.mats:mesh.materials.append(m)
            mesh.polygons.foreach_set('material_index',self.slot)
            mesh.polygons.foreach_set('use_smooth',self.smooth)
            if decal in self.mats or display in self.mats:
                layer=mesh.uv_layers.new(name='Atlas')
                layer.data.foreach_set('uv',[x for p in self.uv for x in p])
            mesh.update()
        obj=bpy.data.objects.new(self.name,mesh)
        bpy.context.collection.objects.link(obj)
        self.obj=obj
        if self.parent:obj.parent=self.parent.obj
        obj.location=blender(self.center-(self.parent.center if self.parent else V((0,0,0))))
def quad(m,a,b,c,d):
    off=P.verts((a,b,c,d))
    P.face(m,list(range(off,off+4)))
def stamp(key,cen,w,h,right=X,up=Y,glow=False):
    u,v,l,j=UV[key]
    u0=(u+1)/2048;u1=(u+l-1)/2048
    v0=1-(v+j-1)/2048;v1=1-(v+1)/2048
    a=V(cen);r=right*(w*.5);t=up*(h*.5)
    off=P.verts([a-r-t,a+r-t,a+r+t,a-r+t])
    P.face(display if glow else decal,list(range(off,off+4)),False,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)])
def sweep(mat,rings,cap=True,smooth=False,loop=False):
    # ccw cross section in local XY, section path goes toward +Z
    n=len(rings[0]);k=len(rings)
    b=P.verts(p for r in rings for p in r)
    if cap:
        P.face(mat,[b+i for i in reversed(range(n))])
        P.face(mat,[b+n*(k-1)+i for i in range(n)])
    for i in range(k if loop else k-1):
        a=b+i*n;e=b+((i+1)%k)*n
        for j in range(n):
            l=(j+1)%n
            P.face(mat,[a+j,a+l,e+l,e+j],smooth)
def rr(x,y,r,steps):
    if r<1e-6:return [(-x,-y),(x,-y),(x,y),(-x,y)]
    return [(cx*(x-r)+r*cos((q+i/steps)*pi*.5),cy*(y-r)+r*sin((q+i/steps)*pi*.5))
        for q,(cx,cy) in enumerate([(1,1),(-1,1),(-1,-1),(1,-1)]) for i in range(steps+1)]
def box(m,p,d,b=0,R=I,axis=2,steps=2):
    # rounded silhouette with bevel at both caps
    c=V(p)
    x,y,z=d
    if axis==0:x,y,z=z,y,x;R=R@Ry(pi/2)
    if axis==1:x,y,z=x,z,y;R=R@Rx(-pi/2)
    x*=.5;y*=.5;z*=.5
    b=max(0,min(b,x*.96,y*.96))
    e=min(b*.44,z*.48)
    levels=[(-z,e),(-z+e,0),(z-e,0),(z,e)] if b else [(-z,0),(z,0)]
    sweep(m,[[c+R@V((i,j,h)) for i,j in rr(x-r,y-r,max(0,b-r),steps)] for h,r in levels])
def rod(m,a,b,r,n=10,taper=1):
    a=V(a);b=V(b)
    axis=(b-a).normalized()
    x=axis.orthogonal().normalized()*r
    y=axis.cross(x)
    ring=[x*cos(i*2*pi/n)+y*sin(i*2*pi/n) for i in range(n)]
    sweep(m,[[a+i for i in ring],[b+i*taper for i in ring]],True,True)
def ring(m,c,axis,r,t,n=32,k=8):
    c=V(c);axis=axis.normalized()
    x=axis.orthogonal().normalized()
    y=axis.cross(x)
    slices=[]
    for i in range(n):
        rad=x*cos(i*2*pi/n)+y*sin(i*2*pi/n)
        slices.append([c+rad*(r+t*cos(j*2*pi/k))-axis*(t*sin(j*2*pi/k)) for j in range(k)])
    sweep(m,slices,False,True,True)
def disc(m,c,axis,r,t,n=18):
    rod(m,V(c)-axis*(t/2),V(c)+axis*(t/2),r,n)
def pipe(m,path,r,n=8):
    for a,b in zip(path,path[1:]): rod(m,a,b,r,n)
def wheel(x,z,ax,side):
    r=radius
    center=V((x,r,z))
    Part(('Front' if ax==0 else 'Rear'+str(ax))+('L' if side<0 else 'R'),center,root)
    # tyre with squared shoulders, raised sidewall bands and deep treads
    def shape(mat,profile,k=36):
        sweep(mat,[[center+V((side*d,rad*cos(side*i*2*pi/k),rad*sin(side*i*2*pi/k))) for i in range(k)]
                   for d,rad in profile],False,True)
    h=.275 if idx==0 else .312
    shape(rubber,[(-.142,h-.018),(-.143,r-.07),(-.127,r-.019),(-.104,r),(.104,r),(.127,r-.019),(.143,r-.07),(.142,h-.018)])
    for gap in [-.065,0,.065]:
        shape(black,[(gap-.006,r+.001),(gap+.006,r+.001)])
    for t in [.026,.088]:
        shape(tyre,[(.142,h+t),(.145,h+t+.004),(.142,h+t+.009)])
    shape(alloy,[(-.135,.015),(-.129,h-.008),(.14,h-.008),(.15,h),(.155,h-.008),(.139,h-.02),(.084,h-.04),(.081,.128),(.101,.09),(.101,.0)])
    for i in range(10):
        a=i*pi/5
        v=Y*cos(a)+Z*sin(a)
        disc(black,center+v*(h-.086)+X*side*.084,X,.031,.009,12)
        disc(chrome,center+v*.112+X*side*.108,X,.016,.027,6)
    disc(steel,center+X*side*.115,X,.09,.08)
    disc(alloy,center+X*side*.155,X,.078,.017)
    if idx==2:
        disc(alloy,center+X*side*.155,X,h-.036,.030,32)
        ring(steel,center+X*side*.171,X,h-.075,.005)
    if ax>0:
        disc(rubber,center-X*side*.296,X,r-.004,.267,32)
    root.use()
def arch(sign,z):
    # actual semicircular cutout with a physical return and rubber surround
    x=sign*hw
    r=radius+.071
    profile=[(z-r,.242)]+[(z-r*cos(i*pi/20),radius+r*sin(i*pi/20)) for i in range(21)]+[(z+r,.242)]
    for i,((a,l),(b,h)) in enumerate(zip(profile,profile[1:])):
        if abs(a-b)>.001:
            pts=[(x,l,a),(x,h,b),(x,sw,b),(x,sw,a)]
            quad(paint,*(pts[::-1] if sign>0 else pts))
        quad(black,(x,l,a),(x,h,b),(x-sign*.095,h,b),(x-sign*.095,l,a))
        rod(tyre,(x,l,a),(x,h,b),.016,6)
        rod(paint,(x-.003*sign,l+.019,a),(x-.003*sign,h+.019,b),.015,6)
    # rounded wheel housing
    inner=radius+.043
    for i in range(10):
        a=z-inner*cos(i*pi/10);b=z-inner*cos((i+1)*pi/10)
        h=radius+inner*sin(i*pi/10);j=radius+inner*sin((i+1)*pi/10)
        quad(steel,(x-sign*.064,h,a),(x-sign*.064,j,b),(x-sign*.67,j,b),(x-sign*.67,h,a))
    box(tyre,(sign*(hw-.68),.668,z),(.038,.776,r*2),.044,axis=0)
    for k in [-1,1]:
        box(gasket,(sign*(hw-.375),.654,z+k*(r-.006)),(.558,.789,.019))
    for k in range(10):
        a=z-inner*cos(k*pi/10);b=z-inner*cos((k+1)*pi/10)
        h=radius+inner*sin(k*pi/10);j=radius+inner*sin((k+1)*pi/10)
        for t in [-.09,-.575]:
            pts=[(x+sign*t,h,a),(x+sign*t,j,b),(x+sign*t,1.043,b),(x+sign*t,1.043,a)]
            quad(gasket,*(pts[::-1] if t*sign>0 else pts))
    box(floor,(sign*(hw-.427),1.045,z),(.55,.055,r*2+.05),.022)
    box(tyre,(sign*(hw-.225),.386,z+r+.034),(.42,.51,.027))
def window(sign,a,b,driver=False):
    x=sign*(hw-.028)
    if b<=a+.02:return
    count=max(1,round((b-a)/(1.46 if driver else 1.65)))
    for i in range(count):
        u=a+(b-a)*i/count
        v=a+(b-a)*(i+1)/count
        mid=(u+v)*.5
        l=v-u
        box(black,(x,(sw+2.49)/2,u),(.063,2.52-sw,.058),.008)
        box(black,(x,(sw+2.49)/2,v),(.063,2.52-sw,.032))
        box(black,(x,sw+.026,mid),(.061,.053,l))
        # single glazing surface
        p=[(x,sw+.035,u),(x,2.505,u),(x,2.505,v),(x,sw+.035,v)]
        quad(glass,*(p if sign>0 else p[::-1]))
        if i%2==0 and l>.8:
            box(black,(x,2.188,mid),(.051,.033,l))
            box(black,(x,2.335,mid-.08),(.051,.308,.031))
            box(steel,(x-sign*.043,2.23,mid-.124),(.045,.037,.089))
        if i%3==1:
            stamp('noentry',(x+sign*.012,2.025,mid),.102,.102,-Z*sign)
def panel(sign,a,b):
    if b<=a:return
    x=sign*(hw-.05)
    length=b-a
    mid=(a+b)/2
    box(paint,(x,(sw+.245)*.5,mid),(.101,sw-.245,length))
    box(shell,(x-sign*.058,(sw+.3)*.5,mid),(.035,sw-.3,length))
    box(tyre,(x,.24,mid),(.097,.066,length))
    if length>.6:
        k=max(1,round(length/1.26))
        for i in range(k):
            l=length/k
            u=a+l*i+.011
            box(seam,(sign*hw,.739,u),(.007,.885,.009))
            box(seam,(sign*hw,1.161,u+l*.5),(.007,.008,l))
            box(steel,(sign*hw,1.08,u+.103),(.009,.049,.107),.014,axis=0)
            for t in [.11,l-.11]:
                box(alloy,(sign*hw,.322,u+t),(.01,.023,.072))
        box(black,(sign*hw,.523,mid),(.013,.072,.135),.021,axis=0)
        box(blinker[sign],(sign*(hw+.009),.522,mid),(.015,.05,.106),.013,axis=0)
def door(mid,width,num):
    x=hw-.03
    box(black,(x,.307,mid),(.11,.181,width))
    box(rail,(x+.013,.406,mid),(.102,.02,width))
    for sign in [-1,1]:
        pivot=V((x,0,mid+sign*(width*.5-.013)))
        box(black,(x-.029,1.45,pivot.z),(.105,2.11,.05))
        z=pivot.z-sign*(width*.25-.009)
        l=width*.5-.015
        Part(('DoorA' if sign<0 else 'DoorB')+str(num),pivot,root)
        for t in [-1,1]:
            box(black,(x,1.464,z+t*(l/2-.022)),(.072,2.106,.048))
        for y,h in [(.468,.13),(1.376,.051),(2.43,.144)]:
            box(black,(x,y,z),(.069,h,l))
        quad(glass,(x,.49,z-l*.5),(x,2.42,z-l*.5),(x,2.42,z+l*.5),(x,.49,z+l*.5))
        stamp('noentry',(x+.006,2.085,z),.14,.14,-Z)
        stamp('warning',(x+.037,1.378,z),min(.32,l*.8),.044,-Z)
        pipe(rail,[(x-.016,.566,z+sign*.152),(x-.091,.59,z+sign*.149),(x-.091,1.008,z-sign*.068),
              (x-.091,1.665,z-sign*.068),(x-.018,1.746,z-sign*.068)],.016)
        box(rail,(x,.418,z),(.082,.023,l-.027))
        root.use()
    box(steel,(x-.12,2.56,mid),(.328,.155,width+.04),.024)
    disc(white,(hw+.013,2.643,mid),X,.077,.009)
    box(black,(hw+.02,2.643,mid),(.009,.07,.018))
    disc(black,(hw+.012,1.132,mid+width*.5+.074),X,.061,.023)
    disc(red,(hw+.023,1.132,mid+width*.5+.074),X,.044,.023)
def face_z(x):
    t=min(1.,abs(x)/hw)
    return front+(.072*t*t+.148*t**16)
def face_strip(mat,y1,y2,offset=0):
    def p(i,y):
        x=i*hw/22.
        return (x,y(abs(i/22.)) if callable(y) else y,face_z(x)+offset)
    for i in range(-22,22):
        quad(mat,p(i,y1),p(i,y2),p(i+1,y2),p(i+1,y1))
def finish_front():
    # Several separate curved pieces follow the real windscreen and panel breaks
    if idx==0:
        edge=lambda t:.568+.168*t**2+.124*t**7
        sill=lambda t:1.088+.036*t**3
    elif idx==1:
        edge=lambda t:.963+.128*t**2+.21*t**8
        sill=lambda t:1.093+.084*t**2+.173*t**8
    else:
        edge=lambda t:1.010+.015*t
        sill=lambda t:1.062+.023*t
    box(paint,(0,2.893,front+.18),(2*hw-.165,.081,.242),.031)
    face_strip(black,.23,.294,.033)
    face_strip(paint,.287,.513)
    face_strip(paint,.213,.242,.051)
    face_strip(seam,.513,.522)
    face_strip(paint,.522,edge)
    face_strip(black,edge,sill)
    face_strip(wind,sill,2.52)
    face_strip(black,2.52,2.838)
    face_strip(paint,2.838,2.915,.004)
    # cabin window seal and curved pillars
    for side in (-1,1):
        for x,m,r in [(hw-.074,black,.072),(hw-.026,paint,.041)]:
            rod(m,(x*side,1.012,face_z(x)+.052),(x*side,2.858,face_z(x)+.052),r)
        box(paint,(side*(hw-.037),1.555,front+.18),(.087,2.58,.151),.038)
        box(black,(side*(hw-.106),1.781,front+.192),(.059,1.464,.109),.022)
        box(orange,(side*.951,2.873,face_z(.951)-.011),(.112,.034,.027),.011)
        box(black,(side*.499,.375,face_z(.499)-.011),(.089,.078,.015),.034)
        disc(steel,(side*.499,.375,face_z(.499)-.022),Z,.03,.021)
        # mounting for both rear-view mirrors
        arm_x=side*(hw+.255)
        pz=front+(.215 if side<0 else -.174)
        box(black,(side*hw,2.697,front+.215),(.11,.132,.124),.029)
        pipe(black,[(side*hw,2.697,front+.215),(arm_x,2.719,pz),(arm_x,2.29,pz)],.034,12)
        box(tyre,(arm_x,1.956,pz),(.232,.608,.113),.062)
        box(black,(arm_x,1.950,pz+.045),(.22,.585,.052),.056)
        box(mirror,(arm_x,2.029,pz+.073),(.195,.398,.011),.033)
        box(mirror,(arm_x,1.753,pz+.073),(.193,.124,.011),.023)
        # twin wipers, pivot at lower corners
        pv=V((side*.828,1.1,front-.033))
        Part('WiperL' if side<0 else 'WiperR',pv,root)
        disc(black,pv,Z,.039,.055)
        t=pv+V((-side*.485,.174,-.013))
        pipe(black,[pv,t,t+Y*.006-X*side*.088],.011)
        rod(black,t-V((-side*.343,.051,0)),t+V((-side*.412,.061,0)),.016,6)
        root.use()
    # interior display backing and front destination board, lettering
    box(tyre,(0,2.637,front+.117),(2.18,.346,.225),.037)
    stamp('route',(0,2.674,front-.007),1.844,.231,-X,Y,True)
    stamp('plate'+str(idx),(0,.387,front-.008),.516,.109,-X)
    stamp('fleet'+str(idx),(-.694,.948 if idx==0 else .801,face_z(.694)-.026),.216,.081,-X)
    stamp('access',(.643,.863 if idx==0 else .803,face_z(.643)-.025),.113,.113,-X)
    if idx==1:
        stamp('brand',(0,1.017,front-.009),.636,.083,-X)
        rod(seam,(-.729,.56,front+.002),(.729,.56,front+.002),.009)
    elif idx==0:
        stamp('brand',(0,.983,front-.01),.337,.045,-X)
        for side in (-1,1):
            rod(white,(side*.111,.92,front-.012),(0,.756,front-.012),.024,6)
        rod(black,(0,.764,front-.028),(-.071,.85,front-.028),.03)
    else:
        for i in [-1,0,1]:
            rod(chrome,(i*.092-.042,.691,front-.02),(i*.092,.768,front-.02),.018,6)
            rod(chrome,(i*.092,.768,front-.02),(i*.092+.042,.696,front-.02),.018,6)
        rod(chrome,(0,.743,front-.024),(0,.885,front-.024),.014,6,.1)
        for s in [-1,1]:
            rod(alloy,(s*.706,.509,face_z(.706)-.009),(s*.913,.976,face_z(.913)-.009),.022)
    for s in [-1,1]:
        if idx==0:
            # sharp black taper, white DRL encircling the headlamp
            path=[(.602,.638),(.797,.778),(1.188,.901),(1.182,.699),(.851,.625)]
            poly=[(s*x,y,face_z(x)-.042) for x,y in path]
            b=P.verts(poly)
            P.face(tyre,list(range(b,b+5))[::s])
            pipe(white,poly+[poly[0]],.02)
            pts=[(.844,.706,.048),(.956,.734,.06),(1.084,.771,.054)]
        elif idx==1:
            pts=[(.822,.765,.055),(.958,.812,.062),(1.097,.863,.069),(.884,.577,.051),(1.018,.627,.047)]
        else:
            box(seam,(s*.987,.735,face_z(.987)-.013),(.23,.471,.035),.069,Rz(-s*.214))
            pts=[(.938,.592,.056),(.986,.731,.057),(1.018,.877,.06)]
        for j,(xx,y,r) in enumerate(pts):
            pos=V((s*xx,y,face_z(xx)-(.056 if idx==0 else .035)))
            disc(black,pos,Z,r+.016,.048)
            disc(chrome,pos-Z*.023,Z,r,.009)
            disc(lamp if j!=2 else blinker[s],pos-Z*.031,Z,r*.682,.015)
            ring(alloy,pos-Z*.041,Z,r*.853,.006,16,5)
        if idx!=2:
            box(black,(s*1.061,.406,face_z(1.061)-.013),(.212,.117,.059),.044,Rz(-s*.185))
            for j in range(3):disc(lamp,(s*(1.008+j*.049),.40-j*.008,face_z(1.061)-.045),Z,.018,.012)
def finish_rear():
    z=rear
    box(paint,(0,.769,z-.093),(2*hw,1.055,.186),.086)
    box(black,(0,1.986,z-.088),(2*hw-.061,1.466,.175),.075)
    box(paint,(0,2.796,z-.099),(2*hw,.247,.194),.056)
    box(tyre,(0,.239,z-.072),(2*hw-.135,.089,.133),.026)
    box(seam,(0,.786,z-.008),(1.728,.982,.047),.048)
    box(paint,(0,.783,z+.011),(1.711,.961,.023),.041)
    for j in range(9):
        box(gasket,(0,1.749+j*.088,z+.004),(2.103,.004,.004))
    box(steel,(0,.346,z+.037),(2.277,.119,.047),.025)
    stamp('plate'+str(idx),(0,.407,z+.069),.524,.112)
    stamp('grille',(0,.797,z+.029),1.486,.409)
    stamp('fleet'+str(idx),(.558,1.139,z+.032),.288,.114)
    stamp('short',(0,2.494,z+.013),.337,.226,X,Y,True)
    stamp('name',(0,1.6,z+.013),1.095,.108)
    for x in [-1,1]:
        box(black,(x*.792,1.16,z+.035),(.112,.051,.019),.009)
        box(chrome,(x*.792,1.165,z+.041),(.078,.021,.017),.008)
        box(tyre,(x*.801,.706,z+.039),(.051,.057,.032),.016)
        disc(chrome,(x*.801,.706,z+.057),Z,.012,.008)
    box(tyre,(0,1.288,z+.011),(2.293,.041,.039),.013)
    box(black,(0,1.367,z+.005),(2.292,.063,.029),.025)
    stamp('livery',(0,1.393,z+.023),1.023,.092)
    if idx!=2:stamp('brand',(0,2.112,z+.012),1.202,.157)
    else:
        for i in [-1,0,1]:
            rod(chrome,(i*.092-.042,1.991,z+.02),(i*.092,2.068,z+.02),.018,6)
            rod(chrome,(i*.092,2.068,z+.02),(i*.092+.042,1.996,z+.02),.018,6)
        rod(chrome,(0,2.043,z+.024),(0,2.185,z+.024),.014,6,.1)
    for x in [-1,1]:
        box(paint,(x*(hw-.044),2.02,z-.113),(.092,1.531,.155),.04)
        box(black,(x*(hw-.169),.824,z+.012),(.196,.874,.041),.073)
        if idx==0:
            for j,m in enumerate([red,white,blinker[x],red]):
                y=.51+.192*j
                disc(steel,(x*(hw-.169),y,z+.036),Z,.085,.019)
                disc(m,(x*(hw-.169),y,z+.048),Z,.069,.023)
                disc(red if m==red else m,(x*(hw-.169),y,z+.063),Z,.038,.012)
        else:
            for i,(y,h,m) in enumerate([(.53,.135,red),(.694,.138,white),(.828,.114,blinker[x]),(1.058,.301,red)]):
                box(m,(x*(hw-.169),y,z+.04),(.154,h,.031),.041)
                for k in range(3):
                    box(m,(x*(hw-.169),y+h*(k-1)*.233,z+.055),(.132,.009,.014))
        box(red,(x*.999,2.818,z+.004),(.171,.053,.019),.023)
        box(red,(x*.589,2.643,z+.006),(.289,.048,.022),.018)
        box(white,(x*.84,.338,z+.067),(.176,.045,.009))
    # raised rear machinery, backstop and service access
    box(shell,(0,1.435,z-.424),(2.31,1.88,.512),.077)
    box(floor,(0,.752,z-.859),(2.32,.81,.56),.052)
    if idx==2:
        box(acetate,(0,3.126,z-.784),(2.113,.517,1.287),.126)
        for s in [-1,1]:
            stamp('grille',(s*1.064,3.163,z-.786),.813,.26,-Z*s)
    elif idx==0:
        box(acetate,(-.177,3.041,z-.706),(.924,.282,1.192),.096)
def roof(start,end,tail):
    length=end-start
    mid=(start+end)*.5
    # floor, skirting, dropped ceiling, roof cap
    box(tyre,(0,.294,mid),(2*hw-.61,.184,length-.009),.054)
    box(floor,(0,.368,mid),(2*hw-.262,.075,length-.009),.024)
    box(shell,(0,2.777,mid),(2*hw-.054,.182,length),.065)
    box(paint,(0,2.874,mid),(2*hw,.121,length),.059)
    for s in [-1,1]:
        x=s*(hw-.066)
        box(black,(x,2.596,mid),(.134,.249,length))
        box(paint,(x,2.769 if idx==2 else 2.811,mid),(.145,.211 if idx==2 else .184,length))
        box(gasket,(x,2.858,mid),(.138,.024,length))
        # air ducts and ceiling lights
        box(shell,(s*(hw-.211),2.571,mid),(.263,.248,length),.03)
        box(steel,(s*(hw-.361),2.566,mid),(.043,.139,length))
        box(white,(s*.59,2.651,mid),(.129,.084,length-.358),.029)
        for i in range(int(length/1.63)):
            z=start+.858+i*1.63
            box(steel,(s*.661,2.614,z),(.028,.017,1.415))
            box(lamp,(s*.59,2.604,z),(.105,.026,1.4))
    if not tail:
        # HVAC enclosure, fans and compressor intake
        z=start+(3.42 if idx==0 else 4.187)
        d=3.46 if idx==0 else 4.81 if idx==1 else 3.677
        box(acetate,(0,3.02,z),(1.831,.267,d),.131)
        box(paint,(0,3.14,z+.23),(1.768,.196,d-.511),.095)
        for s in [-1,1]:
            box(seam,(s*.901,3.046,z+.247),(.018,.012,d-.408))
            stamp('grille',(s*.922,3.056,z-.631),1.433,.103,-Z*s)
        for j in range(2 if idx!=1 else 3):
            c=V((0,3.244,z-d*.5+1.018+j*.997))
            disc(tyre,c,Y,.415,.018,32)
            for k in range(12):
                a=k*pi/6
                b=c+Y*.011
                rod(steel,b,b+V((sin(a)*.389,0,cos(a)*.389)),.009,5)
            for k in range(4):ring(steel,c+Y*.017,Y,.141+.083*k,.009,30,4)
            disc(acetate,c+Y*.019,Y,.079,.04)
        box(acetate,(0,2.972,start+.701),(.863,.103,.58),.039)
    else:
        box(paint,(0,3.046,start+2.401),(1.577,.269,2.094),.129)
        box(acetate,(0,3.142,start+2.595),(1.387,.143,1.313),.061)
    box(acetate,(0,2.992,end-1.715),(.925,.137,.57),.048)
def cockpit():
    c=-.675
    z=front
    # Bus driving position, pedestal, adjustable seat and cabin partition
    box(steel,(c,.574,z+1.354),(.473,.373,.522),.049)
    box(black,(c,.804,z+1.29),(.584,.168,.594),.069)
    box(seat,(c,.886,z+1.291),(.478,.062,.524),.019)
    box(black,(c,1.248,z+1.609),(.566,.961,.148),.093,Rx(.107))
    box(seat,(c,1.294,z+1.536),(.414,.803,.066),.064,Rx(.107))
    box(tyre,(c,1.767,z+1.655),(.374,.227,.162),.058)
    for s in [-1,1]:
        box(black,(c+s*.311,1.118,z+1.31),(.088,.09,.439),.039)
    box(steel,(-.704,.917,z+1.824),(.942,1.002,.087),.047)
    box(steel,(-.187,.922,z+1.238),(.066,1.018,1.19),.022)
    pipe(black,[(-1.203,2.411,z+1.827),(-.19,2.411,z+1.827),(-.19,2.415,z+.876),(-.19,1.295,z+.876)],.028)
    quad(glass,(-1.186,1.416,z+1.824),(-.196,1.416,z+1.824),(-.196,2.414,z+1.824),(-1.186,2.414,z+1.824))
    quad(glass,(-.189,1.416,z+.877),(-.189,1.416,z+1.82),(-.189,2.413,z+1.82),(-.189,2.413,z+.877))
    # lower partition, padded instrument console and handbrake
    box(tyre,(0,.772,z+.236),(2.298,.71,.225),.048)
    box(black,(-.468,1.105,z+.414),(1.355,.246,.579),.059)
    box(steel,(-.44,1.196,z+.333),(1.446,.097,.416),.036)
    box(black,(-1.107,.855,z+1.081),(.204,.777,.944),.049)
    box(gasket,(-1.109,1.231,z+1.023),(.161,.04,.759),.019)
    stamp('board',(-1.109,1.253,z+.921),.294,.134,-Z,-X)
    rod(black,(-1.109,1.252,z+1.197),(-1.109,1.347,z+1.14),.018)
    box(tyre,(-1.109,1.353,z+1.145),(.072,.048,.045),.017)
    for i in range(2):
        box(steel,(c+i*.136,.543,z+.549),(.093,.062,.147),.009,Rx(-.69))
        rod(black,(c+i*.136,.519,z+.569),(c+i*.136,.405,z+.663),.019)
    # swept binnacle and dials with independent needles
    angle=-.552
    R=Rx(angle); up=R@Y; out=R@Z
    panel=V((c,1.355,z+.434))
    box(gasket,panel-X*.005-out*.068,(.613,.267,.171),.059,R)
    box(tyre,panel+out*.019,(.574,.233,.025),.037,R)
    box(black,panel+up*.136,(.588,.027,.221),.013,R)
    for s in [-1,1]:
        a=panel+X*s*.172+out*.041
        disc(steel,a,out,.102,.018,32)
        stamp('speed' if s<0 else 'tach',a+out*.011,.193,.193,X,up,True)
        ring(alloy,a+out*.014,out,.095,.003,32,5)
        Part('SpeedNeedle' if s<0 else 'RpmNeedle',a+out*.019,root)
        n=a+out*.019
        rod(red,n-X*.017,n+X*.087,.0031,6,.45)
        disc(gasket,n,out,.013,.012)
        disc(alloy,n+out*.006,out,.008,.003)
        root.use()
    stamp('bus',panel+up*.042+out*.042,.139,.079,X,up,True)
    stamp('motor',panel-up*.046+out*.042,.139,.074,X,up,True)
    for i in range(5):
        box(red if i==0 else green,panel+X*.024*(i-2)+up*.098+out*.041,(.019,.008,.008),.003,R)
    for s in [-1,1]:
        p=panel+X*.373*s-up*.008
        box(black,p,(.127,.211,.119),.022,R)
        for i in range(2):
            for j in range(3):
                q=p+X*(i-.5)*.053+up*(j-1)*.059+out*.068
                box(steel,q,(.048,.053,.027),.007,R)
                box(black,q+out*.009,(.041,.039,.017),.006,R)
                box(blinker[s] if i==j else green,q+up*.006+out*.019,(.022,.003,.004),0,R)
    # replaceable onboard ticket/route computer
    rod(black,(-.114,1.151,z+.369),(-.081,1.389,z+.472),.021)
    term=V((-.091,1.426,z+.464));Rt=Ry(-.519)@Rx(-.394)
    box(tyre,term,(.23,.288,.062),.026,Rt)
    stamp('terminal',term+Rt@Z*.034,.195,.242,Rt@X,Rt@Y,True)
    for i in range(3):
        q=V((-.242+i*.07,1.232,z+.61))
        disc(tyre,q,Y,.032,.026)
        disc(red if i==0 else green,q+Y*.018,Y,.026,.017)
    # wheel axis inclined rearwards
    hub=V((c,1.254,z+.779))
    Rw=Rx(.584);axis=Rw@Y
    rod(tyre,hub-axis*.804,hub,.089,16,.784)
    rod(steel,hub-axis*.239,hub,.089,16,.712)
    for s in [-1,1]:
        rod(black,hub-axis*.133,hub-axis*.134+X*s*.255,.012)
        rod(tyre,hub-axis*.134+X*s*.178,hub-axis*.134+X*s*.249,.022)
    Part('Steering',hub,root)
    ring(tyre,hub,axis,.224,.022,56,10)
    ring(black,hub+axis*.012,axis,.214,.006,48,6)
    box(tyre,hub,(.187,.075,.142),.031,Rw,axis=1)
    box(black,hub+axis*.034,(.153,.028,.113),.023,Rw,axis=1)
    for s in [-1,1]:
        box(black,hub+X*.141*s,(.136,.032,.073),.012,Rw@Ry(.082*s),axis=1)
        for j in range(3):
            box(steel,hub+X*.139*s+axis*.021+Rw@Z*(j-1)*.018,(.045,.011,.014),.004,Rw)
        rod(gasket,hub+X*.024*s,hub+Rw@Z*.21+X*.059*s,.019)
    if idx<2:
        for s in [-1,1]:
            rod(chrome,hub+axis*.051+X*.022*s-Rw@Z*.017,hub+axis*.051+Rw@Z*.022,.0045)
    else:
        for s in [-1,0,1]:
            rod(chrome,hub+axis*.051+X*(s*.021-.01)+Rw@Z*.011,hub+axis*.051+X*(s*.021+.01)-Rw@Z*.011,.006)
    root.use()
    # rear-view cabin mirror, sun screen, frontal safety rail
    box(black,(.103,2.384,z+.493),(.339,.147,.079),.031,Ry(-.286))
    box(mirror,(.089,2.377,z+.539),(.302,.112,.017),.023,Ry(-.286))
    rod(black,(.101,2.395,z+.489),(.107,2.538,z+.49),.021)
    box(gasket,(-.581,2.392,z+.108),(1.017,.223,.026),.009)
    box(tyre,(-.581,2.275,z+.121),(1.044,.018,.036))
    box(rail,(.698,1.246,z+.403),(1.01,.038,.038),.018)
    for x in [.193,1.173]:
        rod(rail,(x,.813,z+.406),(x,1.256,z+.406),.02)
    # interior destination and clock console above passage
    box(steel,(0,2.483,z+2.013),(1.06,.169,.09),.033)
    stamp('stop',(0,2.485,z+2.062),.963,.128,X,Y,True)
def passenger_seat(x,y,z,sign=1):
    center=V((x,y,z))
    Part(('SeatF' if sign==1 else 'SeatB')+str(len(parts)),(x,y+.062,z),root)
    root.use()
    R=Ry(0 if sign==1 else pi)
    box(shell,center,(.437,.072,.44),.032)
    box(seat,center+Y*.039,(.395,.044,.409),.017)
    box(shell,center+R@Z*.209+Y*.321,(.446,.642,.079),.074,R@Rx(.127))
    box(seat,center+R@Z*.169+Y*.291,(.402,.486,.044),.036,R@Rx(.127))
    stamp('seats',center+R@Z*.145+Y*.295,.361,.441,R@(-X),R@Rx(.127)@Y)
    box(seat,center+R@Z*.249+Y*.351,(.367,.294,.035),.025,R@Rx(.127))
    for k in [-1,1]:
        rod(rail,center+V((.141*k,.601,.255*sign)),center+V((.141*k,.711,.255*sign)),.016,6)
    rod(rail,center+V((-.156,.711,.255*sign)),center+V((.156,.711,.255*sign)),.016,7)
    if y<1.2:
        rod(steel,center-Y*.025,center-Y*.416,.041,6)
def interior(a,b,axles,doors,tail):
    for s in [-1,1]:
        x=s*.464
        start=a+(.118 if tail else 1.909)
        last=b-(.935 if tail or idx!=2 else .111)
        rod(rail,(x,2.225,start),(x,2.225,last),.018)
        count=max(1,int((last-start)/1.801))
        for i in range(count+1):
            z=start+i*(last-start)/count
            rod(rail,(x,2.636,z),(x,2.223,z),.015)
            if i<count:
                for k in range(2):
                    q=z+.452+k*.445
                    rod(tyre,(x,2.228,q),(x,2.05,q),.008,6)
                    pipe(rail,[(x,2.051,q),(x,1.948,q-.072),(x,1.948,q+.072),(x,2.051,q)],.012,6)
        for i,z in enumerate(axles):
            if s==1 and not tail and i==0:
                pass
            else:
                for k in [-1,1]:
                    passenger_seat(.806*s,1.121,z+k*.31,-k)
        # wall seating in usable low-floor bays
        occupied=[(z-.69,z+.69) for z in axles]
        if s>0:occupied += [(z-w*.5-.111,z+w*.5+.111) for z,w in doors]
        left= start if tail else a+2.102
        for u,v in sorted(occupied+[(last,last)]):
            if u-left>.631:
                n=max(1,int((u-left)/.735))
                for i in range(n):
                    z=left+(u-left)/n*(i+.5)
                    passenger_seat(s*.972,.793,z)
                    if u-left>1.433 and not(s>0 and i==0):
                        passenger_seat(s*.53,.793,z)
            left=max(left,v)
        for z in ([k for k,_ in doors] if s<0 else [t+m*.5+.091 for t,m in doors]):
            qx=s*(.42 if s==1 else .451)
            if z>=start-.211:
                pipe(rail,[(qx,.41,z),(qx,2.239,z),(qx,2.625,z)],.018)
                box(tyre,(qx,1.478,z),(.054,.128,.067),.022)
                disc(red,(qx-s*.031,1.489,z),X,.025,.025)
    for j,(z,w) in enumerate(doors):
        k=z+w/2+.061
        box(shell,(.848,.827,k),(.629,.844,.062),.028)
        rod(rail,(.556,.424,k),(.556,2.524,k),.018)
        rod(rail,(1.18,1.279,k),(.558,1.279,k),.018)
        box(rail,(.591,1.521,k-.061),(.171,.284,.111),.046)
        box(tyre,(.591,1.523,k-.114),(.141,.241,.046),.027)
        box(green,(.591,1.569,k-.14),(.112,.072,.011),.005)
        disc(alloy,(.591,1.477,k-.146),Z,.034,.013)
def section(a,b,axles,doors,tail=False):
    roof(a,b,tail)
    end=b-.713 if tail or idx!=2 else b
    for s in [-1,1]:
        gaps=[]
        for i,k in enumerate(axles):
            arch(s,k)
            gaps.append((k-radius-.071,k+radius+.071))
            wheel(s*(hw-.194),k,2 if tail else i,s)
        if s>0:
            for j,(k,w) in enumerate(doors):
                gaps.append((k-w/2,k+w/2))
                door(k,w,j+(2 if tail else 0))
        left=a
        for u,v in sorted(gaps+[(b,b)]):
            panel(s,left,u)
            left=v
        left=a
        for u,v in ([(k-w/2,k+w/2) for k,w in doors] if s>0 else [])+[(end,end)]:
            window(s,left,u,driver=left==a and not tail)
            left=v
        if end<b:
            box(paint,(s*(hw-.043),(sw+2.762)/2,(b+end)*.5),(.095,2.76-sw,b-end))
            stamp('grille',(s*(hw+.009),2.262 if idx==2 else 1.603,end+.377),.526,.611,-Z*s)
            if idx==2:
                stamp('grille',(s*(hw+.009),1.582,end+.377),.526,.611,-Z*s)
        if not tail:
            xx=s*(hw+.009)
            k=axles[0]+radius+.32
            stamp('badge',(xx,.916,k),.163,.223,-Z*s)
            stamp('access',(xx,1.094,axles[0]-.211),.109,.109,-Z*s)
            stamp('fleet'+str(idx),(xx,1.106,axles[0]+.149),.221,.084,-Z*s)
            if s==1:
                stamp('route',(xx,2.604,axles[0]+.779),1.476,.169,-Z*s,Y,True)
                if idx!=2:stamp('brand',(xx,2.603,a+.569),.681,.098,-Z*s)
        if s==-1 and not tail:
            stamp('livery',(s*(hw+.009),.811,axles[0]+1.758),1.587,.141,-Z*s)
        for k in [a+.24,b-.277]:
            box(orange,(s*hw,2.824,k),(.018,.056,.102),.015,axis=0)
    interior(a,b,axles,doors,tail)
def bellows():
    # Separate pleat sections. Godot interpolates their heading over the joint.
    for i in range(13):
        z=4.7+i*.1
        Part('Pleat%02d'%i,(0,0,z),base)
        sections=[]
        for dz,r in [(-.058,1.138),(0.,1.227),(.058,1.138)]:
            sections.append([(x,1.605+y,z+dz) for x,y in rr(r,r+.104,.126,3)])
        sweep(fabric,sections,False)
        box(floor,(0,.366,z),(2.193,.066,.213))
        for s in [-1,1]:
            box(shell,(s*1.041,1.355,z),(.041,1.893,.161))
    base.use()
    disc(steel,(0,.407,5.3),Y,1.016,.028,48)
    ring(tyre,(0,.424,5.3),Y,.949,.009,48,5)
def build(index):
    global idx,hw,sw,front,rear,radius,base,root,parts,tex
    global blinker,paint,acetate,seam,tyre,rubber,black,glass,wind,mirror,alloy,chrome,steel,rail,seat,red,lamp,orange,white,green,shell,floor,decal,display,gasket,fabric
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    idx=index
    hw=[1.25,1.275,1.275][idx];sw=[1.218,1.224,1.265][idx]
    front=[-4.475,-6.,-5.3][idx];rear=[4.475,6.,12.7][idx]
    radius=.435 if idx==0 else .485
    tex=bpy.data.images.load(str(ROOT/'art/buses_atlas.png'))
    tex.pack()
    paint=material('Baltic blue',['3dc4dc','43ccdd','6cbdd3'][idx],.239,.256)
    acetate=material('Enamel cap',['3ec6e0','44cde2','70c9dd'][idx],.305,.118)
    seam=material('Panel joints','276574',.416,.24)
    tyre=material('Carbon','181c23',.602)
    rubber=material('Tires','24242a',.803)
    black=material('Graphite','10151d',.258,.134)
    gasket=material('Soft grip','303941',.635)
    glass=material('Side glass','203046',.114,.378,.45)
    wind=material('Windshield','335a6c',.128,.281,.166)
    mirror=material('Reflective glass','aec4cd',.062,.952)
    alloy=material('Alloy','c3c0bd',.312,.586)
    chrome=material('Trim','d9e3ed',.187,.791)
    steel=material('Brushed','56616c',.406,.522)
    rail=material('Railings','f6b426',.312,.21)
    seat=material('Upholstery','28527b',.762)
    fabric=material('Accordion','898980',.842)
    red=material('Brake lights','e72918',.241,.213,emit=.345)
    blinker={s:material('SignalLeft' if s<0 else 'SignalRight','ff9c2a',.229,.223,emit=.88) for s in [-1,1]}
    orange=material('Markers','ff9c2a',.229,.223,emit=.51)
    white=material('Pearl','eaf2fa',.246,.221)
    lamp=material('Lamps','fff0cd',.211,.117,emit=.243)
    green=material('LCD','55dfa1',.263,.043,emit=.422)
    shell=material('Shell','c2c7ca',.647)
    floor=material('Floor','565d61',.88)
    decal=material('Decals','ffffff',.499,decal=True)
    display=material('Screens','ffffff',.393,decal=True,emit=1.18)
    parts=[]
    base=root=Part('Coach')
    finish_front()
    cockpit()
    if idx==0:
        section(front+.22,rear-.101,[-2.35,2.15],[(-3.654,1.04),(.371,1.317)])
    elif idx==1:
        section(front+.22,rear-.101,[-3.3,2.6],[(-4.986,1.318),(-.279,1.32),(4.247,1.306)])
    else:
        section(front+.22,4.7,[-2.6,3.2],[(-4.286,1.308),(.612,1.334)])
        bellows()
        root=Part('Trailer',(0,0,5.3),base)
        section(5.9,rear-.101,[9.75],[(7.118,1.302),(11.383,1.312)],True)
    finish_rear()
    for part in parts:part.finish()
    print('BUS',idx,len(parts),'parts',sum(len(p.faces) for p in parts),'polygons')
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'art'/f'buses{idx}.blend'),compress=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT/'game'/'models'/f'bus{idx}.glb'),export_format='GLB',export_animations=False,
        export_yup=True,export_image_format='AUTO',export_cameras=False,export_lights=False)
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    for index in map(int,args or range(3)): build(index)
