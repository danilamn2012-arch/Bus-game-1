"""Generate the Nevsky facade, storefront and lightmap atlas. Run with Python 3, Pillow & NumPy."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import math
import random as rand
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "game/world/facades"
OUT.mkdir(exist_ok=True, parents=True)
rand.seed(1712)
rng = np.random.default_rng(1903)

# Two matching canvases. Red is paint tint, green glass, blue window light.
N = (0,0,0)
T = (255,0,0)
G = (0,255,190)
L = (0,0,255)
atlas = Image.new("RGB",(2048,2048),(194,188,171))
masks = Image.new("RGB",atlas.size,N)
S=2
def init(bg="#efe9da", mask=T, h=400):
    global pic,buf,p,m
    pic=Image.new("RGB",(400*S,h*S),bg)
    buf=Image.new("RGB",pic.size,mask)
    p,m=ImageDraw.Draw(pic),ImageDraw.Draw(buf)

def xy(pts): return [round(S*x) for x in pts]
def box(x1,y1,x2,y2,c,mask=N):
    if x2<x1 or y2<y1: return
    q=xy([x1,y1,x2,y2])
    p.rectangle(q,c); m.rectangle(q,mask)
def line(pts,c,w=1,mask=N):
    q=xy(pts)
    p.line(q,c,max(1,round(w*S)));m.line(q,mask,max(1,round(w*S)))
def poly(pts,c,mask=N):
    q=xy(pts)
    p.polygon(q,c);m.polygon(q,mask)
def oval(x,y,rx,ry,c,mask=N):
    q=xy([x-rx,y-ry,x+rx,y+ry])
    p.ellipse(q,c);m.ellipse(q,mask)
def arc(cx,cy,rx,ry,c,w=1,a=180,b=360,mask=N):
    q=xy([cx-rx,cy-ry,cx+rx,cy+ry])
    p.arc(q,a,b,c,round(w*S));m.arc(q,a,b,mask,round(w*S))
def save(i):
    # Gutters repeat the edges, including corners, to remove texture bleed.
    x,y=(i%5)*408,((i//5)*408 if i<20 else 1632+((i-20)//5)*68)
    h=400 if i<20 else 60
    for canv,crop in [(atlas,pic),(masks,buf)]:
        tile=np.asarray(crop.resize((400,h),Image.Resampling.LANCZOS))
        canv.paste(Image.fromarray(np.pad(tile,((4,4),(4,4),(0,0)),'edge')),(x,y))

def masonry(course=38,vary=1):
    for k,j in enumerate(range(0,400,course)):
        lum=rand.randint(239,252)
        box(0,j,400,j+course,(lum,lum-2,lum-6),T)
        line([0,j,400,j],"#a4a19a",2,T);line([0,j+2,400,j+2],"#ffffff",1.5,T)
        if vary:
            for x in range(25 if k%2 else 135,400,220):
                line([x,j+1,x,j+course],"#adaaa6",1.6,T)
                line([x+2,j+1,x+2,j+course],"#ffffff",1.6,T)
def ledge(x,y,w,h,ornate=False):
    for off,col in [(1.72,"#c0bbb2"),(1.47,"#a4a098"),(1.23,"#8d877d")]:
        box(x-w*.47,y+h,x+w*.47,y+h*off,col,T)
    for off,k,col in [(1,0.44,"#9f9685"),(.86,.456,"#d1c9b5"),(.74,.449,"#f8f5e8"),(.63,.465,"#beb5a4"),
                      (.5,.478,"#e3dbcf"),(.34,.48,"#aaa393"),(.24,.5,"#f7f5eb"),(.05,.5,"#fffdf7")]:
        box(x-w*k,y,x+w*k,y+h*off,col)
    if ornate:
        for xx in range(round(x-w*.445),round(x+w*.45),10):
            box(xx,y+h*.63,xx+5,y+h*1.22,"#8f8778");box(xx+1,y+h*.62,xx+5,y+h,"#f0ebe1")
def shaft(x,y1,y2,d):
    box(x-d*.55,y1,x+d*.53,y2,"#a09887")
    for a,b,col in [(-.42,.37,'#e1dccd'),(-.3,-.25,'#fcf9eb'),(-.1,.06,'#d7cfc2'),(.21,.32,'#bdb3a3')]:
        box(x+a*d,y1,x+b*d,y2,col)
    for y in (y1+5,y2-15):
        box(x-d*.68,y,x+d*.68,y+10,'#bfb6a5')
        box(x-d*.7,y+3,x+d*.7,y+6,'#eee9df')
        box(x-d*.62,y+8,x+d*.62,y+9,'#a39c90')

def rose(x,y,r):
    oval(x,y+r*.13,r,r,"#93897b")
    oval(x,y,r*.94,r*.94,"#efeada")
    oval(x,y,r*.8,r*.8,"#b5aa98")
    for k in range(8):
        a,b=math.cos(k*math.pi/4),math.sin(k*math.pi/4)
        oval(x+a*r*.51,y+b*r*.51,r*.24,r*.23,"#eae4d7")
    oval(x,y,r*.29,r*.29,"#938979")
    oval(x-1,y-1,r*.22,r*.22,"#fcf9ed")

def cartouche(x,y,k=1):
    # Relief in a frieze, a central rosette and mirrored volutes.
    for sign in [-1,1]:
        pts=[]
        for i in range(41):
            t=i/40
            pts.extend((x+sign*k*(8+t*68),y+math.sin(t*7.7)*10*k))
        line([v+(3 if i%2 else 0) for i,v in enumerate(pts)],"#9a907f",5*k)
        line(pts,"#f1eada",5*k)
        for i in range(5,37,8):
            xx,yy=pts[i*2:i*2+2]
            poly([xx,yy,xx+sign*13*k,yy-9*k,xx+sign*5*k,yy+1*k],"#f1eada")
        rose(x+sign*70*k,y-2,8*k)
    rose(x,y-2,14*k)

def frame(x0,y0,x1,y1,arched,half=False):
    w=x1-x0; cx=(x0+x1)/2
    r=w*.5 if arched else w*.24
    if half: r=0
    cy=y0+r
    for d,c,mask in [(32,'#bcb7ad',T),(27,'#a29c90',T),(23,'#f1eee4',N),(19,'#aba291',N),(16,'#e9e3d5',N),
                     (11,'#ccbfad',N),(8,'#efe8d8',N),(6,'#a2998a',N),(3,'#7c7568',N),(0,"#242b32",N)]:
        box(x0-d,cy if r else cy-d,x1+d,y1+d*.3,c,mask)
        if r:
            oval(cx,cy,w*.5+d,r+d,c,mask)
            box(x0-d+.5,cy,x1+d-.5,y1-d,c,mask)
    if r:
        # Pale glass fanlight with a radial glazing pattern.
        oval(cx,cy,w*.48,r*.96,"#56616a",G)
        for a in range(15,168,30):
            line([cx,cy,cx+w*.49*math.cos(math.radians(a)),cy-r*math.sin(math.radians(a))],"#d8caba",4)
        arc(cx,cy,w*.32,r*.6,"#d9cdb8",4)
        for a in range(0,181,30):
            t=math.radians(a)
            line([cx+(w*.5+9)*math.cos(t),cy-(r+9)*math.sin(t),cx+(w*.5+24)*math.cos(t),cy-(r+24)*math.sin(t)],"#80776c",2)
    return cy

def panes(x,y,w,h,i):
    cols=[2,2,3,2,2,3][i%6]
    dark=i in (2,4,7,9,10)
    wood="#55473e" if dark else "#e2dacf"
    edge="#201f24" if dark else "#8a8379"
    box(x,y,x+w,y+h,edge)
    # Sea glass with soft vertical gradients and textile curtains behind panes.
    for k in range(cols):
        for row in [0,1]:
            x0=x+k*w/cols+3; x1=x+(k+1)*w/cols-3
            y0=y+(0 if row==0 else .285)*h+3;y1=y+(.28 if row==0 else 1)*h-3
            lum=rand.uniform(.72,1.3)
            for yi in range(int(y0),int(y1+2)):
                v=(yi-y0)/(y1-y0)
                c=(int((69-v*29)*lum),int((90-v*32)*lum),int((104-v*34)*lum))
                box(x0,yi,x1,yi+1,c,G)
            if row:
                if i%4!=3:
                    sign= -1 if k!=0 else 1
                    xx=x1 if sign<0 else x0
                    a=w/cols*rand.uniform(.34,.65)
                    for seg in range(11):
                        f=seg/11
                        b=int(125+math.sin(seg*1.6)*26)
                        pts=[xx, y0,xx+sign*a*(1-f),y0,xx+sign*a*.32*(1-f),.36*y0+.64*y1,xx+sign*a*.61*(1-f),y1,xx,y1]
                        poly(pts,(b-10,b,b+3),(0,174,113))
                else:
                    for yy in range(round(y0)+4,round(y1)-8,6):
                        line([x0,yy,x1,yy],"#838b91",3,(0,196,129))
            t=(y1-y0)*.20
            poly([x0,y0,x1,y0,x1,y0+t,x0,y0+t*1.82],"#667e8a",(0,255,166))
            line([x0,y1,x0,y0,x1,y0],"#25262b",3,(0,98,78))
            line([x0-1,y1+1,x1+1,y1+1,x1+1,y0-1],wood,2.4)
            if i in (0,3,5,8,11) and row:
                a=(y0+y1)/2
                line([x0,a,x1,a],wood,4)
    for k in range(cols+1):
        a=x+w*k/cols
        line([a,y,a,y+h],wood,5)
    for a in (y+2,y+h*.28,y+h-3):
        line([x,a,x+w,a],edge,11)
        line([x,a-2,x+w,a-2],wood,6)

def apartment(i):
    init("#f8f7f1")
    if i in [3,4,6,9,10]: masonry([40,41,44][i%3],i%2)
    if i==10:
        for y in range(0,400,20):
            for x in range(-20*(y//20%2),400,40):
                v=rand.randint(201,247)
                box(x+1,y+1,x+39,y+19,(v,v-5,v-8),T)
                line([x+1,y+20,x+39,y+20],"#dad9d4",2)
    w=[154,140,188,140,172,184,158,142,163,180,155,158][i]
    y0=[111,81,73,125,66,100,88,127,83,56,86,111][i]
    y1=[332,332,334,315,346,322,331,334,317,341,326,343][i]
    x0=200-w/2;x1=200+w/2
    arched=i in (1,4,8,9)
    straight=i in (0,2,3,5,7,11)
    cy=frame(x0,y0,x1,y1,arched,straight)
    panes(x0,cy,w,y1-cy,i)
    if i in (0,3,5,7,11):
        shaft(x0-20,y0-25,y1,21)
        shaft(x1+20,y0-25,y1,21)
        ledge(200,y0-34,w+104,17,True)
        if i in (0,3,11):
            a=200-w*.5-42;b=400-a
            poly([a,y0-34,200,y0-90,b,y0-34],"#c0b9a7")
            line([a-5,y0-30,200,y0-87,b+5,y0-30],"#938979",16)
            line([a-6,y0-35,200,y0-92,b+6,y0-35],"#ede6d7",11)
            rose(200,y0-53,12)
        else:
            cartouche(200,y0-60,.90)
    elif i in (1,4,6,8,9,10):
        poly([184,y0-31,216,y0-31,210,y0+12,190,y0+12],"#958e81")
        poly([185,y0-32,215,y0-32,209,y0+7,191,y0+7],"#f6efe0")
        rose(200,y0-13,10)
        if i in (1,8):
            for xx in (x0-14,x1+14): shaft(xx,cy-2,y1,25)
            for xx in (x0-10,x1+10): rose(xx,cy-66,15)
            ledge(200,20,w+119,12)
        elif i==10:
            ledge(200,17,w+136,12,True)
    else:
        ledge(200,y0-39,w+98,15)
    for x in (x0-4,x1+4):
        box(x-11,y1+17,x+11,y1+40,"#9b9386")
        box(x-10,y1+17,x+9,y1+37,"#efeada")
        box(x-8,y1+17,x+5,y1+33,"#cbc0ae")
    ledge(200,y1,w+89,15)
    if i in (0,2,3,5,7,8,10): cartouche(200,y1+43,.73)
    save(i)

def lamp(x,y):
    line([x,89,x,y],"#756452",2,(0,55,61))
    poly([x-3,y,x+3,y,x+15,y+9,x-15,y+9],"#c07a48",(0,65,194))
    oval(x,y+9,13,3,"#fff4bf",L)
    oval(x,y+12,4,4,"#fffeda",L)

def mannequin(x,y,t):
    c1,c2=rand.choice([("#8c5549","#d3a071"),("#edc3a9","#c2a295"),("#516373","#394353"),("#aea18e","#773c39")])
    v=(0,30,169)
    line([x-8,y+50,x-10,y+95],c2,8,v)
    line([x+8,y+50,x+10,y+95],c2,8,v)
    oval(x,y-17,8,11,"#cdada0",v)
    line([x,y-9,x,y],"#cda289",8,v)
    if t:
        poly([x-14,y+3,x+14,y+3,x+23,y+66,x-23,y+66],c2,v)
    else:
        box(x-12,y+2,x+12,y+70,c2,v)
    line([x-23,y+43,x-16,y,x-5,y-2,x+6,y-2,x+16,y,x+23,y+43],c1,11,v)
    poly([x-15,y,x+15,y,x+12,y+38,x-12,y+38],c1,v)
    line([x-5,y-2,x,y+14,x+6,y-2],"#e6d4bb",3,v)
    line([x,y+16,x,y+37],c2,1.8,v)

def bookshelf(x,y,w,h):
    box(x,y,x+w,y+h,"#281f24",(0,116,76))
    for k in range(5):
        edge=y+h*(k+1)/5
        a=x+4
        while a<x+w-5:
            d=rand.randint(3,9)
            col=rand.choice(("#884d34","#906d43","#454851","#cbc1a2","#83453b","#827061","#a8704b","#c7b498","#445b55"))
            box(a,edge-rand.randint(12,21),a+d-1,edge-1,col,(0,102,149))
            line([a,edge-5,a+d-1,edge-5],"#bca889",1,(0,85,158))
            a+=d
        line([x,edge,x+w,edge],"#674438",4,(0,52,80))
        line([x+1,edge-2,x+w,edge-2],"#bca889",1,(0,95,124))

def street_glass(x,y,w,h,i):
    box(x,y,x+w,y+h,'#39444f',(0,219,88))
    box(x+3,y+3,x+w-3,y+h-5,"#564540",(0,187,86))
    # Interior in perspective, shelves and shop merchandise.
    r=(0,153,87)
    for k in (-1,1):
        cx=x+w*(k+1)/2
        poly([cx,y,cx-k*29,y+h*.28,cx-k*29,y+h*.73,cx,y+h],"#3e3836",r)
    poly([x,y,x+w,y,x+w-28,y+h*.24,x+28,y+h*.24],"#50413b",r)
    poly([x,y+h,x+w,y+h,x+w-28,y+h*.72,x+28,y+h*.72],"#ac8a67",(0,85,124))
    for k in range(4):
        b=y+h*(1-(k/5)*.28)
        a=x+(k/5)*28
        line([a,b,x+w-(a-x),b],"#655248",2,r)
    for xx in range(round(x+14),round(x+w),35):
        line([xx,y,(xx-200)*.65+200,y+h*.24],"#715a46",2,(0,111,125))
    box(x+21,y+h*.21,x+w-21,y+h*.73,"#9c7354",(0,156,98))
    for xx in range(round(x+27),round(x+w-30),24):
        line([xx,y+h*.24,xx,y+h*.72],"#66443b",2,r)
    if i==12:
        for xx in (x+24,x+76,x+w-129,x+w-77):
            bookshelf(xx,y+h*.22,53,h*.49)
        box(x+18,y+h*.7,x+w-13,y+h*.88,"#5a3d32",(0,162,94))
        line([x+13,y+h*.69,x+w-13,y+h*.69],"#bd996b",6,(0,118,136))
        for xx in range(82,315,23):
            for a in range(rand.randint(2,7)):
                yy=y+h*.68-a*4
                box(xx,yy-3,xx+19,yy,rand.choice(('#984c40','#5a6567','#cebd9c','#debb8c')),(0,186,159))
    elif i in (13,17):
        for xx in (x+28,x+w-76):
            bookshelf(xx,y+h*.24,49,h*.46)
        for xx in [135,200,270]:
            mannequin(xx,y+h*.82-98,rand.randint(0,1))
            oval(xx,y+h*.82,19,3,"#423b39",r)
        box(x+13,y+h*.82,x+w-15,y+h*.9,'#876854',r)
    elif i in (14,18):
        for xx in [x+58,x+w-56]:
            bookshelf(xx-23,y+h*.21,47,h*.42)
        box(x+62,y+h*.31,x+w-58,y+h*.54,"#373536",r)
        for k in range(5):
            line([x+90,y+h*.34+k*8,x+w-rand.randint(76,150),y+h*.34+k*8],"#edcfab",2,(0,125,179))
        for xx in (110,208,296):
            yy=y+h*.68
            for sign in (-1,1):
                line([xx+sign*37,yy-4,xx+sign*37,yy+40],"#302729",5,r)
                line([xx+sign*18,yy+14,xx+sign*37,yy+14],"#463433",6,r)
                line([xx+sign*18,yy+14,xx+sign*18,yy+42],"#333135",3,r)
            line([xx,yy,xx,yy+42],"#433337",7,r)
            oval(xx,yy,33,5,"#ba8462",r)
            box(xx-7,yy-7,xx+1,yy-1,"#ffebc1",(0,71,203))
            line([xx-9,yy-2,xx+6,yy-2],"#ffe1bf",2,(0,68,162))
    else:
        bookshelf(x+29,y+h*.26,60,h*.46)
        bookshelf(x+w-89,y+h*.26,60,h*.46)
        box(160,y+h*.22,240,y+h*.76,"#313339",(0,151,121))
    for xx in [x+47,200,x+w-47]:
        lamp(xx,y+h*rand.uniform(.15,.26))
    # Layered silhouettes of opposite buildings, dull sky, pavement reflections.
    over=Image.new("RGBA",pic.size,(0,0,0,0))
    pen=ImageDraw.Draw(over)
    for n in range(4):
        a,b=x+w*n/4,x+w*(n+1)/4
        base=y+h*rand.uniform(.43,.64)
        pen.rectangle(xy((a,y,b,base)),(98,130,153,115))
        for xx in range(round(a)+6,round(b)-8,17):
            for yy in range(round(y+8),round(base-18),27):
                pen.rectangle(xy((xx,yy,xx+10,yy+16)),(29,53,73,71))
    pen.polygon(xy([x+w*.64,y,x+w*.89,y,x+w*.49,y+h,x+w*.30,y+h]),(156,183,191,37))
    pen.polygon(xy([x+w*.57,y,x+w*.61,y,x+w*.25,y+h,x+w*.21,y+h]),(156,183,191,26))
    pic.paste(over,mask=over)
    line([x,y+h,x,y,x+w,y,x+w,y+h],"#25262c",7)
    line([x+6,y+h,x+6,y+5,x+w-6,y+5,x+w-6,y+h],"#736657",3)
    for off in ([.3,.7] if i in (15,16) else [.5] if i==18 else [.25,.75]):
        a=x+w*off
        line([a,y,a,y+h],"#29282c",10);line([a-3,y,a-3,y+h],"#967d62",2)
    if i in (15,16):
        for sign in (1,-1):
            a=200+sign*14
            line([a,y+h*.42,a,y+h*.72],"#c1a669",5)
            line([a-1,y+h*.44,a-1,y+h*.68],"#fff4c8",1.3)
    else:
        box(x+5,y+h-14,x+w-5,y+h-1,"#312c29")
        line([x+5,y+h-11,x+w-5,y+h-11],"#997b5e",3)
    line([x,y+h*.19,x+w,y+h*.19],"#29282b",7)
    line([x,y+h*.19-3,x+w,y+h*.19-3],"#7c6751",2)

def shop(i):
    init("#eeece5")
    masonry(39 if i%2 else 44,0)
    box(0,348,400,400,'#847970')
    for x in range(0,400,134):
        box(x,351,x+129,396,'#91877e');line([x,351,x+128,351],'#b4aaa0',2)
        box(x+3,353,x+125,394,'#918982')
    box(0,348,400,354,"#716a67")
    box(0,348,400,350,"#b9afa2")
    if i==19:
        # Passage into the courtyard, cast-iron gates.
        y=frame(61,56,339,400,True)
        oval(200,y,136,135,"#161a22")
        box(64,y,336,400,"#171c24")
        box(129,226,271,375,"#383d40")
        oval(200,225,71,73,"#363e40")
        box(142,226,258,375,"#55575a")
        poly([66,400,141,358,258,358,334,400],"#665953")
        for a in range(80,331,11):
            top=y-math.sqrt(127**2-(200-a)**2)
            line([a,top,a,390],"#0e1114",5)
            line([a+2,top,a+2,390],"#4e4b45",1)
            oval(a,top+22,3,7,"#685a47")
        for y in (178,195,245,325,366,382): line([64,y,336,y],"#0d1013",6)
        for x in range(79,330,22):
            arc(x,285,11,38,'#13171a',4,0,360)
            arc(x,340,9,13,'#181619',3,0,360)
        ledge(200,7,385,12)
        save(i);return
    entry=i in (15,16)
    width=187 if entry else 278
    x=200-width/2
    bottom=369 if entry else 331
    y=frame(x,89,400-x,bottom,False,i not in (16,18))
    street_glass(x,y,width,bottom-y,i)
    if entry:
        for k in range(3):
            box(x-21-k*7,369+6*k,400-x+21+k*7,373+6*k,"#b9afa2")
            box(x-21-k*7,373+6*k,400-x+21+k*7,376+6*k,"#665a50")
        for a in (x-49,400-x+49):
            shaft(a,67,349,32)
            ledge(a,52,61,17)
            box(a-7,180,a+7,213,"#544533")
            box(a-4,183,a+4,209,"#ffedab",L)
    else:
        ledge(200,333,width+62,12)
    ledge(200,0,400,10)
    ledge(200,64,365,11,True)
    save(i)

SIGNS=[
("КНИЖНАЯ  ЛАВКА",0),("СЕВЕРНЫЙ ВЕТЕР",3),("Кофейня «Апрель»",2),("ПЕТРОГРАДЪ",0),("ПЕКАРНЯ",1),
("Проспект",2),("КЛАССИКА",0),("ЦВЕТЫ • ПОДАРКИ",1),("Фонтанка",2),("ОПТИКА",1),
("АРТ • ГАЛЕРЕЯ",3),("БАЛТИЙСКИЙ БАНК",0),("Чайная",2),("ЛАДОГА",3),("ПАТИССЕРИЯ",0),
("ГАРМОНИЯ",3),("Ателье",2),("ТЕАТРАЛЬНАЯ КАССА",1),("СЕРЕБРО",0),("Булочная № 7",2),
("АПТЕКА",1),("САЛОН ЧАСОВ",0),("Ресторан «Мосты»",2),("МУЗЫКА",3),("КАМЕННЫЙ ОСТРОВ",0),
("ГАСТРОНОМ",1),("СПОРТ",1),("Мороженое",2),("БЕЛЫЕ НОЧИ",3),("НЕВСКИЙ ПРОСПЕКТ",1)]
def sign(n):
    word,t=SIGNS[n]
    c,fg=([("#283739","#e8c794"),("#252b37","#f3dfb6"),("#6b3032","#efd1a1"),("#5a4035","#fff2dd"),
           ("#424035","#f4e3bf"),("#213633","#ebd5a4"),("#21394c","#f3eddf")][n%7])
    if n==20: c,fg="#175348","#dcefd3"
    if n==29: c,fg="#254066","#fcfbf7"
    init(c,N,60)
    if t in (0,2) or n==29:
        line([6,5,394,5,394,55,6,55,6,5],fg,1,(0,0,157))
        for a in (25,375):
            if len(word)<16:
                poly([a-8,30,a,25,a+8,30,a,35],fg,(0,0,206))
    if n==20:
        for a in (45,355):
            box(a-12,26,a+12,34,fg,L);box(a-4,18,a+4,42,fg,L)
    typ=["noto/NotoSerifDisplay-Bold","open-sans/OpenSans-Semibold","noto/NotoSerif-BoldItalic","open-sans/OpenSans-Regular"][t]
    spacing=[3.4,2.4,.4,4.2][t]
    for size in range(39,12,-1):
        f=ImageFont.truetype('/usr/share/fonts/truetype/'+typ+'.ttf',size*S)
        length=sum(f.getlength(ch)/S+spacing for ch in word)-spacing
        if length<(319 if len(word)<16 else 356): break
    x=(400-length)/2
    bbox=f.getbbox(word)
    y=(60-(bbox[1]+bbox[3])/S)*.5
    for ch in word:
        p.text((round((x+1)*S),round((y+1.5)*S)),ch,font=f,fill="#0b1219")
        p.text((round(x*S),round(y*S)),ch,font=f,fill=fg)
        m.text((round(x*S),round(y*S)),ch,font=f,fill=L)
        x+=f.getlength(ch)/S+spacing
    save(20+n)

def noise_and_age():
    # Stucco patina, subtle stone mottling, differential fading and granular finish.
    a=np.asarray(atlas,dtype=np.float32)
    wear=np.zeros((2048,2048),np.float32)
    for scale,strength in ((1,4),(2,2),(4,2),(16,2.1),(43,2.3)):
        u=rng.normal(118,32,(2048//scale,2048//scale)).clip(0,255).astype('uint8')
        v=np.asarray(Image.fromarray(u).resize((2048,2048),Image.Resampling.BICUBIC),np.float32)
        wear+=strength*(v-118)/32
    wear[1632:,:]*=.24
    a+=wear[:,:,None]
    return Image.fromarray(a.clip(0,255).astype('uint8'))

if __name__=="__main__":
    for i in range(12): apartment(i)
    for i in range(12,20): shop(i)
    for i in range(30): sign(i)
    noise_and_age().save(OUT/'nevsky.png')
    masks.resize((1024,1024),Image.Resampling.BOX).save(OUT/'lights.png')
