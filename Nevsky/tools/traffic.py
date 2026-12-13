"""Generate traffic assets with Blender 4.3+.
HOME=/tmp/traffichome blender -b --factory-startup --python Nevsky/tools/traffic.py
Axes here: X to driver's right, Y forward, Z up. UVs are deliberately used
for surface/motion IDs, see life.gdshader. Mesh local origin on ground.
"""
from pathlib import Path
from math import *
from mathutils import Vector
import bpy, bmesh

project = Path(__file__).resolve().parents[1]
assets = project/'game/world/traffic'
assets.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
mat = bpy.data.materials.new('Street colour')
mat.use_nodes=True
vc=mat.node_tree.nodes.new('ShaderNodeVertexColor')
vc.layer_name='Pigment'
mat.node_tree.links.new(vc.outputs['Color'],mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])
V=Vector
# Surface IDs (shared between people and cars).
plain,paint,window,metal,head,tail,jacket,pants,skin,hair,bag=range(11)
rubber='14181d'; chrome='b7bdc3'; black='090b10'; alloy='727880'; tar='292c34'
glass='324357'; white='f6f7fa'; red='df2022'; orange='fcaa21'
vertices={}
faces=[]; uv=[]; colors=[]
swatches={}
def pigment(c):
    if c not in swatches:
        rgb=[int(c[i:i+2],16)/255 for i in (0,2,4)]
        swatches[c]=tuple(((v+.055)/1.055)**2.4 if v>.04045 else v/12.92 for v in rgb)+(1,)
    return swatches[c]

def vertex(p):
    p=tuple(round(float(a),6) for a in p)
    if p not in vertices: vertices[p]=len(vertices)
    return vertices[p]

def face(pts,c,k=0,m=0):
    idx=tuple(dict.fromkeys(vertex(p) for p in pts))
    if len(idx)<3:return
    faces.append(idx); uv.extend([(k,1-m)]*len(idx)); colors.extend([pigment(c)]*len(idx))

def bridge(a,b,c,k=0,m=0,close=True):
    for i in range(0 if close else 1,len(a)):
        face([a[i-1],a[i],b[i],b[i-1]],c,k,m)

def loft(rings,c,k=0,m=0,cap=True):
    for a,b in zip(rings,rings[1:]): bridge(a,b,c,k,m)
    if cap:face(rings[0][::-1],c,k,m);face(rings[-1],c,k,m)

def box(p,d,c,k=0,m=0,bevel=0):
    x,y,z=p; w,l,h=[i/2 for i in d]; b=min(bevel,w*.95,l*.95)
    profile=[(-w+b,-l),(w-b,-l),(w,-l+b),(w,l-b),(w-b,l),(-w+b,l),(-w,l-b),(-w,-l+b)] if b else [(-w,-l),(w,-l),(w,l),(-w,l)]
    loft([[(x+i,y+j,z+t) for i,j in profile] for t in (-h,h)],c,k,m)

def section(x,y,z,w,l,n=10):
    return [(x+cos(i*tau/n)*w,y+sin(i*tau/n)*l,z) for i in range(n)]

def egg(p,d,c,k=0,m=0,n=8,rings=5):
    x,y,z=p; a,b,h=d
    loft([section(x,y,z+sin(t)*h,max(.05,cos(t))*a,max(.05,cos(t))*b,n)
          for t in [-.5*pi+i*pi/rings for i in range(rings+1)]],c,k,m)

def rod(a,b,r,c,k=0,m=0,n=6):
    a=V(a); b=V(b); axis=(b-a).normalized()
    u=axis.orthogonal().normalized(); v=axis.cross(u)
    rings=[[p+(u*cos(i*tau/n)+v*sin(i*tau/n))*r for i in range(n)] for p in [a,b]]
    loft(rings,c,k,m)

def finish(name,at):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata(list(vertices.keys()),[],faces)
    mesh.uv_layers.new(name='Role')
    mesh.color_attributes.new(name='Pigment',type='FLOAT_COLOR',domain='CORNER')
    for loop in mesh.loops:
        mesh.uv_layers.active.data[loop.index].uv=uv[loop.index]
        mesh.color_attributes.get('Pigment').data[loop.index].color=colors[loop.index]
    bm=bmesh.new();bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    for f in bm.faces:f.smooth=True
    for e in bm.edges:e.smooth=e.is_manifold and e.calc_face_angle(100)<radians(39)
    bm.to_mesh(mesh);bm.free();mesh.update()
    obj=bpy.data.objects.new(name,mesh);bpy.context.scene.collection.objects.link(obj)
    obj.location=at
    obj.data.materials.append(mat)
    mesh.calc_loop_triangles()
    print(name,len(vertices),len(mesh.loop_triangles))
    vertices.clear();faces.clear();colors.clear();uv.clear()
    return obj

def wheel(xo,fo,r,side,front):
    # Tire shoulder and hub. The shader rotates spoke geometry in local Y/Z.
    def p(depth,rad,t):
        return (side*(xo+depth),fo+sin(t)*rad,r+cos(t)*rad)
    def ring(depth,rad,n=18): return [p(depth,rad,tau*i/n) for i in range(n)]
    motion=1 if front else 2
    rings=[ring(a,b*r) for a,b in [(-.175,.86),(-.163,.95),(-.147,1),(.008,1),(.041,.95),(.052,.79),(.048,.66)]]
    loft(rings,rubber)
    loft([ring(.049,.69*r),ring(.057,.65*r),ring(.053,.58*r)],alloy,metal,cap=False)
    face(ring(.05,.58*r),tar)
    for i in range(6):
        a=tau*i/6
        face([p(.059,.16*r,a-.42),p(.059,.66*r,a-.15),p(.059,.66*r,a+.11),p(.059,.16*r,a+.33)],chrome,metal,motion)
    loft([ring(.057,.18*r,10),ring(.066,.15*r,10)],alloy,metal)
    face(ring(.067,.10*r,10),black)

def plate(f,z,d):
    box((0,f,z),(.537,.02,.134),rubber)
    box((0,f+.011*d,z),(.514,.005,.111),'eff1ec')
    for i in range(8):
        x=(i-3.5)*.056
        h=.061 if 1<=i<=3 else .047
        box((x,f+.014*d,z),(.022,.003,h),tar)
    box((.124,f+.016*d,z),(.005,.003,.098),rubber)

def car(name,L,W,H,wheelbase,wheel_r,front_roof,rear_roof,trunk,belt,taxi=False,suv=False,van=False):
    a=L*.5; b=W*.5; front=wheelbase/2+.02; rear=-wheelbase/2+.02
    # Longitudinal stations for body panels and recessed wheel cavities
    arch_r=wheel_r*1.13
    clearance=.184 if suv else .139
    def width(f):
        return b*(1-.028*(f/a)**2-.116*max(0,(abs(f)/a-.89)/.11)**1.85)
    def waist(f):return belt+.044*(-f/a)-(.085 if van else .12)*max(0,(f/a-.49)/.51)
    body_paint='ffffff'
    stations=[-a,-.968*a,-.918*a,-.89*a,-.36*a,0,.32*a,.89*a,.94*a,.972*a,a]
    for f in [front,rear]:
        for i in range(-4,5):stations.append(f+sin(i*pi/8)*arch_r)
        stations.extend([f+arch_r+.005,f-arch_r-.005])
    stations=sorted(set(stations))
    def body_section(f,sign):
        top=waist(f); w=width(f)
        dist=min(abs(f-front),abs(f-rear))
        low=clearance if dist>arch_r+.0001 else wheel_r+sqrt(max(0,arch_r**2-dist**2))
        points=[(w-.030,low),(w-.003,max(low,top-.187)),(w,top-.092),(w-.022,top-.03),(w-.059,top),(w*.66,top+.036),(0,top+.044)]
        return [(sign*x,f,y) for x,y in points]
    for sign in (-1,1):
        for f,g in zip(stations,stations[1:]):
            left=body_section(f,sign);right=body_section(g,sign)
            bridge(left,right,body_paint,paint,close=False)
            # Inner arch and dark line along bottom sill.
            p=left[0];q=right[0]
            face([p,q,(q[0]-.255*sign,g,q[2]),(p[0]-.255*sign,f,p[2])],black)
            face([(p[0]+sign*.003,f,p[2]),(q[0]+sign*.003,g,q[2]),(q[0]+sign*.010,g,q[2]+.025),(p[0]+sign*.010,f,p[2]+.025)],tar if suv or van else 'b7b7b7',0 if suv or van else paint)
        for f in (front,rear):
            wheel(width(f)-.048,f,wheel_r,sign,f==front)
            disc=[(sign*(width(f)-.226),f+arch_r*sin(t),wheel_r+arch_r*cos(t)) for t in [i*pi/12 for i in range(-6,7)]]
            face(disc,black)
    box((0,0,(clearance+.72)/2),(W-.45,L-.15,.72-clearance),rubber)
    # Continuous arching roof with steep/glazed ends. Roof seam is twisted
    # gently across width to suggest curvature of safety glass.
    wind=.502*a if not van else .69*a
    rear_base=-a*trunk
    rear_top=-a*rear_roof
    front_top=a*front_roof
    top_b=b-(.109 if van else .192)
    def cabin(f):
        fraction=max(0,min(1,(f-rear_top)/(front_top-rear_top)))
        t=sin(fraction*pi)
        top=H-.043+.036*t
        yy=waist(f)+.015
        w=width(f)-.051
        size=top_b+.021*t
        return [(x,f,z) for x,z in [(-w,yy),(-size-.036,top-.057),(-size,top-.008),(-size*.55,top+.011),(0,top+.021),(size*.55,top+.011),(size,top-.008),(size+.036,top-.057),(w,yy)]]
    cabin_stations=[rear_top,rear_top+.071,(rear_top+front_top)/2,front_top-.076,front_top]
    for f,g in zip(cabin_stations,cabin_stations[1:]):
        bridge(cabin(f),cabin(g),body_paint,paint,close=False)
    for f,base,d in [(front_top,wind,1),(rear_top,rear_base,-1)]:
        top=cabin(f)[1:-1]
        lower=[(x*1.071,base+d*.035*(1-abs(x/top_b)),waist(base)+.044) for x,_,_ in top]
        bridge(top,lower,glass if d==1 or not van else body_paint,window if d==1 or not van else paint,close=False)
        for sign,i in [(-1,0),(1,-1)]:
            face([top[i],lower[i],(sign*(width(base)-.052),base,waist(base)),cabin(f)[i]],body_paint,paint)
            rod(top[i],lower[i],.031,'ececec',paint)
        # Seal above the boot and hood.
        bridge(lower,[(x,y,z-.063) for x,y,z in lower],black,close=False)
    for sign in [-1,1]:
        def sidepoint(f,amount,dx=0):
            lower=(width(f)-.05)*sign
            upper=cabin(f)[1][0]*(-sign)
            return (lower+(upper-lower)*amount+sign*dx,f,waist(f)+.019+(cabin(f)[1][2]-waist(f)-.019)*amount)
        split=(-.035 if not van else .232)*a
        for f0,f1,g0,g1 in [(rear_base,rear_top,split,split-.042),(split,split-.042,wind,front_top)]:
            dark=van and f0==rear_base
            border=[sidepoint(f0,.0,.004),sidepoint(f1,1,.004),sidepoint(g1,1,.004),sidepoint(g0,.0,.004)]
            face(border,body_paint,paint)
            if dark:continue
            def pane(pad,e):
                return [sidepoint(f0+pad,.024,e),sidepoint(f1+pad,.92,e),sidepoint(g1-pad,.92,e),sidepoint(g0-pad,.024,e)]
            # Use strips rather than stacked faces on curved flanks.
            bridge(border,pane(.034,.009),rubber)
            face(pane(.038,.0095),glass,window)
            rod(border[0],border[-1],.012,chrome,metal)
            for f in [f0]:
                if abs(f)>abs(rear)-arch_r-.03: continue
                q=body_section(f,sign)
                for a1,b1 in zip(q[:4],q[1:5]): rod(a1,b1,.004,tar,n=4)
            handle=max(rear+.35,min(f0+.23,front-.53))
            box(((width(handle)-.001)*sign,handle,waist(handle)-.106),(.029,.157,.028),chrome,metal,bevel=.012)
        for f in (rear_top,front_top):
            rod(sidepoint(f,0),sidepoint(f,1),.019,'ededed',paint)
        if suv or van:
            rod((sign*(top_b-.061),rear_top+.165,H+.043),(sign*(top_b-.061),front_top-.173,H+.043),.025,tar)
        # Mirrors
        sf=wind-.166
        rod((sign*(b-.097),sf,belt+.04),(sign*(b+.104),sf,belt+.116),.028,rubber)
        egg((sign*(b+.08),sf,belt+.124),(.106,.092,.073),body_paint,paint,0,8,4)
        egg((sign*(b+.085),sf-.05,belt+.118),(.094,.043,.058),glass,window,0,8,4)
    for d in (-1,1):
        f=d*a; z=waist(f)
        # Nose/rear shell return and skirt. Leave room for contrasting insert.
        cap=body_section(f,1)+body_section(f,-1)[::-1]
        face(cap,body_paint,paint)
        box((0,f+d*.009,clearance+.039),(b*1.66,.067,.078),rubber,bevel=.028)
        if d==1:
            box((0,f+d*.028,clearance+.154),(b*1.31,.048,.173),black,bevel=.021)
            box((0,f+d*.035,z-.117),(b*.94,.063,.193),rubber,bevel=.024)
            for j in range(3): box((0,f+d*.069,z-.081-.042*j),(b*.914,.009,.009),alloy,metal)
            egg((0,f+d*.085,z-.123),(.062,.014,.047),chrome,metal,0,8,4)
        plate(f+d*.062,clearance+.252 if d==1 else z-.238,d)
        for sign in (-1,1):
            # Swept lamps wrap around the corners.
            lamp_h=.11 if d>0 else (.25 if van else .125)
            def lampstrip(a0,a1,depth,clr,role):
                def corners(fact,z0):return [(sign*w*b, d*(a*(1-fall)+depth), z+z0-shift) for w,fall,shift in [(.48,0,.0),(.823,.001,.005),(.882,.017,-.008),(.949,.065,-.028)]]
                bridge(corners(0,a0*lamp_h-.058),corners(1,a1*lamp_h-.058),clr,role,close=False)
            lampstrip(-1.43,.17,.036,rubber if d>0 else '540f17',plain)
            lampstrip(-1,.03,.044,'a0b4c6' if d>0 else red,metal if d>0 else tail)
            lampstrip(-.3,-.08,.048,white if d>0 else 'ff5131',head if d>0 else tail)
            if d==1:
                for t in [.59,.725]:egg((sign*t*b,a+.049,z-.118),(.044,.014,.038),'ebfaff',head,0,8,3)
                box((sign*b*.754,a+.029,clearance+.153),(.123,.045,.086),rubber)
                box((sign*b*.754,a+.054,clearance+.15),(.076,.01,.023),'e4edf5',head)
            else:box((sign*b*.712,-a-.024,clearance+.103),(.11,.026,.032),red,tail)
    if not van:
        box((0,rear_base-.022,waist(rear_base)+.093),(.31,.038,.029),red,tail)
        rod((.011,rear_top+.113,H-.003),(.011,rear_top+.04,H+.108),.008,rubber)
    if taxi:
        box((0,-.05,H+.068),(.433,.162,.126),orange,bevel=.028)
        for sign in [-1,1]:
            for i in range(-5,6):
                f=.131*i
                box((sign*(width(f)+.003),f,waist(f)-.221),(.018,.138,.152),white)
                box((sign*(width(f)+.013),f,waist(f)-.221+(-1)**i*.035),(.008,.123,.070),black)
    if van:
        for i in [-1,1]:
            for loc in [waist(rear_base)+.219,H-.211]:
                box((i*.802,-a+.058,loc),(.072,.078,.099),red,tail)
        box((0,-a+.021,(belt+H)/2),(.013,.052,H-belt),tar)
    finish(name,((len(bpy.context.scene.objects)%3-1)*3.1,len(bpy.context.scene.objects)//3*6,0))

car('Sedan',4.69,1.82,1.47,2.77,.326,.188,.469,.778,.924)
car('Hatch',4.12,1.73,1.493,2.52,.308,.187,.707,.942,.941)
car('Estate',4.734,1.82,1.552,2.79,.335,.203,.756,.949,.959)
car('Cross',4.53,1.896,1.673,2.68,.37,.229,.682,.921,1.044,suv=True)
car('Taxi',4.52,1.778,1.45,2.65,.315,.171,.442,.752,.894,taxi=True)
car('Delivery',5.31,1.99,2.235,3.126,.368,.432,.935,.994,1.158,van=True)

def person(name,style,x):
    # Motion tags. Shader has a two-link knee, secondary swing at elbows.
    # Anatomical dimensions correspond to a 1.77 m adult before instance scale.
    def lathe(rows,c,k,m,n=8):
        loft([section(*row,n) for row in rows],c,k,m)
    warm='edd2b5'; shoes='2b292a'; light='f5f5f5'; tint='e1e1ea'
    woman=style in (1,3)
    coat=style==1
    casual=style==2
    hooded=style in [2,3]
    sh=.18 if woman else .205
    waist=.148 if woman else .165
    hip=.186 if woman else .178
    # Trouser creases, raised heel, shoes and a light rubber sole.
    for sign in (-1,1):
        m=3 if sign==-1 else 4
        def leg(*args):return [(sign*xx,f,h,w,d) for xx,f,h,w,d in args]
        lathe(leg((.106,-.01,.087,.05,.06),(.099,-.005,.124,.058,.071),(.104,-.004,.146,.053,.065),
                  (.102,.013,.372,.062,.083),(.097,.024,.467,.064,.076),(.091,.009,.508,.067,.083),
                  (.093,.0,.724,.089,.092),(.083,-.008,.868,.092,.11),(.084,0,.974,.092,.118)),light,pants,m,8)
        lathe(leg((.106,.054,.009,.066,.132),(.106,.055,.033,.066,.132)),tint,0,m)
        lathe(leg((.106,.054,.033,.065,.132),(.106,.049,.067,.065,.131),(.106,-.014,.117,.059,.072)),shoes,0,m)
        if casual:
            box((.106*sign,.076,.082),(.094,.036,.014),tint,0,m)
    egg((0,-.015,.922),(hip,.132,.115),light,pants,0,10,5)
    # Jacket follows the waist and shoulder break. Coat on one silhouette.
    outer=[]
    if coat:
        outer=[(0,-.009,.714,.218,.153),(0,-.005,.868,.202,.152)]
    outer.extend([(0,-.002,.936,.196,.135),(0,-.009,1.076,waist+.011,.118),(0,.008,1.233,sh-.016,.137),
                  (0,.013,1.34,sh,.146),(0,.002,1.405,sh+.023,.123),(0,.012,1.48,.142,.104),(0,.015,1.50,.094,.084)])
    lathe(outer,light,jacket,0,12)
    if not coat:
        lathe([(0,0,.907,.2,.137),(0,0,.94,.198,.136)],'a3a1a1',jacket,0,12)
    for (x1,y1,z1,w1,d1),(x2,y2,z2,w2,d2) in zip(outer,outer[1:]):
        if z2>1.41:continue
        face([(-.006,y1+d1+.003,z1),(.006,y1+d1+.003,z1),(.006,y2+d2+.003,z2),(-.006,y2+d2+.003,z2)],'68696d',jacket)
    if coat:
        lathe([(0,-.006,1.058,waist+.021,.124),(0,-.007,1.093,waist+.022,.125)],'9c8270',bag,0,10)
    if not hooded:
        # Contrast V collar
        face([(-.064,.134,1.444),(0,.163,1.316),(.064,.134,1.444)],'ece9e2')
    else:
        egg((0,-.117,1.389),(.168,.103,.119),tint,jacket,0,10,4)
        lathe([(0,0,1.428,.127,.121),(0,-.019,1.481,.135,.132),(0,0,1.52,.092,.10)],tint,jacket,0,10)
    # Elbows forward, thumb separated by angled mitten shape
    for sign in (-1,1):
        m=5 if sign==-1 else 6
        lathe([(sign*(sh+.054),.071,.89,.043,.049),(sign*(sh+.055),.063,.929,.049,.055),(sign*(sh+.062),-.008,1.103,.061,.071),
               (sign*(sh+.05),-.024,1.145,.066,.07),(sign*sh,.0,1.373,.071,.096),(sign*(sh-.019),.002,1.42,.061,.081),
               (sign*(sh-.039),0,1.453,.036,.062)],light,jacket,m)
        lathe([(sign*(sh+.054),.093,.762,.025,.048),(sign*(sh+.06),.091,.817,.032,.049),(sign*(sh+.054),.074,.894,.032,.041)],warm,skin,m,7)
        if style in [0,2]:
            # Backpack straps
            rod((sign*.123,.124,1.309),(sign*.134,.030,1.457),.022,tar,0,0,5)
            rod((sign*.134,.030,1.457),(sign*.137,-.188,1.321),.022,tar,0,0,5)
            rod((sign*.137,-.181,1.075),(sign*.157,-.011,1.128),.022,tar,0,0,5)
    if style in [0,2]:
        lathe([(0,-.177,1.021,.138,.071),(0,-.181,1.077,.158,.095),(0,-.168,1.331,.154,.086),(0,-.158,1.411,.111,.077)],light,bag,0,9)
        box((0,-.25,1.114),(.23,.084,.104),'a5a1a1',bag,0,.035)
        box((0,-.286,1.156),(.185,.02,.012),tar)
    if style==1:
        # Handbag and scarf.
        rod((.234,.053,.844),(.23,-.047,.704),.009,tar,0,6)
        rod((.234,.053,.844),(.23,.169,.704),.009,tar,0,6)
        box((.239,.071,.634),(.13,.281,.169),'bba79b',bag,6,.037)
        box((.244,.072,.688),(.141,.291,.051),'f6e8df',bag,6,.043)
        egg((0,.026,1.469),(.136,.134,.066),tint,bag,0,9,4)
        face([(.007,.16,1.47),(.064,.16,1.47),(.11,.139,1.157),(.054,.157,1.151)],tint,bag)
    lathe([(0,.026,1.423,.054,.06),(0,.046,1.584,.056,.055)],warm,skin,0)
    # Chin to forehead, ears, brow, eyes and bridge of nose
    lathe([(0,.085,1.525,.046,.054),(0,.057,1.556,.07,.092),(0,.041,1.618,.081,.105),
           (0,.04,1.676,.084,.097),(0,.033,1.721,.066,.079),(0,.03,1.744,.035,.041)],warm,skin,0,10)
    for sign in (-1,1):
        egg((.081*sign,.038,1.608),(.015,.021,.029),warm,skin,0,6,3)
        face([(.017*sign,.146,1.628),(.044*sign,.133,1.627),(.044*sign,.133,1.619),(.017*sign,.146,1.622)],'554135')
    face([(-.014,.143,1.594),(.014,.143,1.594),(0,.156,1.589),(0,.142,1.62)],'d6b198',skin)
    face([(-.022,.146,1.568),(.02,.146,1.567),(0,.147,1.562)],'a05f57')
    scalp_h=1.697 if woman else 1.683
    lathe([(0,-.013,1.565,.067,.066),(0,-.011,1.631,.086,.069),(0,.033,scalp_h,.093,.115),
           (0,.035,1.738,.08,.102),(0,.023,1.773,.046,.061)],light,hair,0,10)
    if style==1:
        lathe([(0,-.057,1.393,.113,.052),(0,-.048,1.568,.098,.061),(0,-.033,1.703,.088,.05)],light,hair,0,9)
    if style==3:
        egg((0,-.053,1.739),(.064,.074,.066),light,hair,0,8,4)
    if casual:
        lathe([(0,.021,1.664,.102,.127),(0,.024,1.707,.101,.125),(0,.034,1.767,.087,.102),
               (0,.046,1.797,.039,.037)],'c7c7cf',jacket,0,10)
        egg((0,.139,1.673),(.099,.086,.011),'a0a0a5',jacket,0,8,4)
    finish(name,(x,-3.23,0))

person('Hiker',0,-1.2)
person('Coat',1,-.4)
person('Runner',2,.4)
person('Jacket',3,1.2)
bpy.context.scene.render.engine='BLENDER_EEVEE_NEXT'
bpy.ops.wm.save_as_mainfile(filepath=str(project/'art/traffic.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(assets/'traffic.glb'), export_format='GLB',export_colors=True) if bpy.app.version<(4, 2, 0) else bpy.ops.export_scene.gltf(
    filepath=str(assets/'traffic.glb'),export_format='GLB',export_vertex_color='ACTIVE',export_materials='EXPORT',
    export_attributes=False,export_cameras=False,export_animations=False,export_yup=True)
