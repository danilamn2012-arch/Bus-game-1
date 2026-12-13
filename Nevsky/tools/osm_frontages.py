"""Read .osm XML extracts for Nevsky Prospekt from the current folder using pyosmium.
Example queries https://api.openstreetmap.org/api/0.6/map?bbox=WEST,SOUTH,EAST,NORTH
Bounding boxes in doc/MAP.md. No network use at runtime.
"""
import osmium as osm, glob, math, json, pathlib
ways = {}
for path in sorted(glob.glob('*.osm')):
    for e in osm.FileProcessor(path).with_locations():
        if e.is_way() and e.id not in ways:
            ways[e.id] = (dict(e.tags),[(n.lon,n.lat) for n in e.nodes if n.location.valid()])
for path in sorted(glob.glob('*.osm')):
    for e in osm.FileProcessor(path,osm.osm.RELATION):
        if 'building' in e.tags:
            for m in e.members:
                if m.role=='outer' and m.ref in ways: ways[m.ref][0].update(dict(e.tags))

def project(p):
    x,y=(p[0]-30.32639)*55900,(59.93535-p[1])*111410
    a=.24235
    u,v=x*math.cos(a)+y*math.sin(a),-x*math.sin(a)+y*math.cos(a)
    if u>2300:
        u,v=2300+math.cos(.375)*(u-2300)+math.sin(.375)*v, -math.sin(.375)*(u-2300)+math.cos(.375)*v
    return u,v

out = pathlib.Path(__file__).resolve().parents[1]/'game/world/addresses.gd'
with out.open('w') as dest:
    print('extends RefCounted\n## © OpenStreetMap contributors • ODbL 1.0 • www.openstreetmap.org/copyright', file=dest)
    for side,name in [(1,'SOUTH'),(-1,'NORTH')]:
        row=[]
        for t,p in ways.values():
            if 'building' not in t or not p: continue
            pts=[project(a) for a in p]
            s,x=min(pts,key=lambda a:abs(a[1]))
            if not -835<s<3580 or not 6<x*side<26: continue
            f=[u for u,v in pts if abs(v)<abs(x)+4.2]
            if max(f)-min(f)<8: continue
            levels=t.get('building:levels','0')
            row.append([round(min(f)),round(max(f)),int(levels) if levels.isdigit() else 0,t.get('addr:housenumber','').split(' лит')[0],max(17,round(abs(x),1))])
        print('const',name,'= [',file=dest)
        for r in sorted(row):print('\t'+json.dumps(r,ensure_ascii=False)+',',file=dest)
        print(']',file=dest)
        print(name,len(row))
