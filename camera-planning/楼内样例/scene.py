"""Build the classroom cutaway and the illustrative community in Blender 4.3."""
from collections import defaultdict
from math import sin, cos, pi, radians
from random import Random
import bpy
from mathutils import Vector
from model import W, D, H, cy, cy1, x0, y0, south, north, school, apartments, floors

rng = Random(21)
groups = defaultdict(lambda: ([], [], []))
group = 'base'
WHITE, PAPER, INK, WOOD, TEAL, DARK = 'fcfaf2','eeeee8','374953','e0aa65','158879','23504f'
stone, steel = '899b9b', '57707a'


def mesh(c, verts, faces):
    v, f, colors = groups[group]
    n = len(v)
    v.extend(verts)
    f.extend(tuple(i+n for i in face) for face in faces)
    colors.extend([c]*len(faces))


def box(c, x, y, z, w, d, h):
    x, y, z = x-w/2, y-d/2, z-h/2
    mesh(c, [(x+i*w,y+j*d,z+k*h) for k in (0,1) for i,j in ((0,0),(1,0),(1,1),(0,1))],
         [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def tube(c, start, end, radius, sides=10, top=1):
    a,b=Vector(start),Vector(end)
    normal=(b-a).normalized()
    u=normal.orthogonal().normalized()*radius
    v=normal.cross(u)
    verts=[p+scale*(cos(t*2*pi/sides)*u+sin(t*2*pi/sides)*v)
           for p,scale in ((a,1),(b,top)) for t in range(sides)]
    faces=[(i,(i+1)%sides,(i+1)%sides+sides,i+sides) for i in range(sides)]
    mesh(c,verts,faces+[list(reversed(range(sides))),list(range(sides,sides*2))])


def plant(x,y,s=1):
    tube('c97855',(x,y,0),(x,y,.47*s),.21*s,14,1.3)
    for j in range(13):
        t=j*2.4
        r=rng.uniform(.13,.45)*s
        q=(x+r*cos(t),y+r*sin(t),s*(1.45-r/s*1.4))
        tube(rng.choice(('3b8665','69a056','387650','8db657')),(x,y,s*.4),q,.095*s,5,.20)


def desk(x,y,accent):
    box('eed19a',x,y,.735,.59,.87,.065)
    box('a57a50',x,y,.64,.48,.76,.14)
    box(accent,x-.55,y,.46,.46,.48,.055)
    box(accent,x-.78,y,.72,.045,.49,.27)
    for side in (-1,1):
        box(steel,x,y+side*.34,.36,.048,.044,.69)
        box(steel,x,y+side*.34,.038,.49,.047,.05)
        box(steel,x-.61,y+side*.19,.23,.046,.039,.45)
        box(steel,x-.61,y+side*.19,.033,.39,.044,.04)
        box(steel,x-.78,y+side*.19,.56,.037,.035,.25)
    if rng.random()<.35:
        box(rng.choice(('78bcc1','cb7759','fad47c','6a91c9')),x,y+.16,.783,.30,.235,.023)
        box(WHITE,x+.02,y+.16,.798,.24,.2,.01)


def classroom(n,y,accent):
    global group
    group='Furniture '+str(n)
    for i in range(5):
        for j in range(6):
            desk(2.18+i*1.45,y+1.13+j*1.18+(j//2)*.40,accent)
    box('d4a05f',9.83,y+4.5,.103,1.93,7,.20)
    box('b37847',9.83,y+4.5,.214,1.92,7,.025)
    box('faf1d9',9.38,y+4.52,.72,.68,1.62,.98)
    box(WOOD,9.38,y+4.52,1.245,.82,1.76,.09)
    box('39505b',9.4,y+4.45,1.46,.047,.61,.35)
    box('39505b',9.4,y+4.45,1.33,.1,.06,.20)
    box('d3dbd8',10.865,y+4.5,1.92,.11,5.9,1.87)
    box('216458',10.79,y+4.5,1.92,.06,5.76,1.74)
    box('a5b3b4',10.73,y+4.5,1.02,.18,5.86,.07)
    for j in range(3):
        box('c4dad3',10.74,y+2.7+j*1.68,1.95,.024,.02,1.42)
    for j in range(5):
        box('d3eadb',10.741,y+2.1,1.45+.22*j,.013,rng.uniform(.4,.83),.018)
    tube(INK,(10.875,y+4.5,3.24),(10.77,y+4.5,3.24),.305,28)
    tube(WHITE,(10.77,y+4.5,3.24),(10.75,y+4.5,3.24),.27,28)
    for dy,dz in ((-.12,.08),(.034,.19)):
        tube(INK,(10.723,y+4.5,3.24),(10.723,y+4.5+dy,3.24+dz),.018)
    plant(10.2,y+.57,1.2)
    plant(.55,y+8.45,1.3)
    box('bd8e58',.4,y+4.55,.54,.48,4.5,1.08)
    box('ebc487',.4,y+4.55,1.08,.52,4.54,.07)
    for i in range(18):
        for j in (0,1):
            h=rng.uniform(.24,.41)
            box(rng.choice(('eed6a0','709e96','f2eadb','cf8262','7396b3')),
                .637,y+2.45+i*.245,j*.48+.09+h/2,.09,.21,h)
    for j in (0,1,2):
        box('f7f5e9',.46,y+3+j*1.4,1.17,.26,.47,.13)


# (Eye, aim point, horizontal field of view)
CAMERAS = {
    'A': ((.28,10.5,2.85),(9.28,10.5,-.55),94),
    'B': ((10.72,10.5,2.85),(1.72,10.5,-.55),94)
}
DOORS=[(2.15,cy,1),(8.85,cy1,-1)]
LOCKER=[4.55,9.08,6.45,9.51]


def interior():
    global group
    group='Slab'
    box('536970',W/2,D/2,-.315,W+.32,D+.32,.3)
    box('fcf7ed',W/2,D/2,-.112,W+.38,D+.38,.12)
    for lbl in (south,north):
        left,bottom,_,right,top,_=floors[lbl]
        group='Floor '+lbl
        for i in range(20):
            for j in range(6):
                box(rng.choice(('e5c599','eacfaa','e3c498','e9cfaa','e3c79e')),
                    (left-x0)+(j+.5)*W/6,bottom-y0+(i+.5)*(top-bottom)/20,-.026,W/6-.005,(top-bottom)/20-.003,.052)
    group='Hall floor'
    for i in range(22):
        for j in range(6):
            box('c4d8d7' if j in (0,5) else 'e4e9e6',.25+i*.5,cy+.25+j*.5,-.024,.492,.492,.052)
    for y in (9.46,11.54):
        box('579991',5.5,y,.004,10.9,.04,.006)
    # Section cuts are only for display. The ray test uses all full-height walls.
    for y in (4.5,16.5):
        group='Blackboard walls'
        box(PAPER,W,y,1.86,.18,9,3.72)
        box(DARK,W,y,3.735,.195,9,.04)
        box('81b9ac',W-.09,y,.5,.024,9,.96)
    for x,y,d in DOORS:
        for a,b in ((0,x-.65),(x+.65,W)):
            group='Corridor partitions'
            box('f2ebda',(a+b)/2,y,.695,b-a,.16,1.39)
            box('8fbaa9',(a+b)/2,y+d*.082,.56,b-a,.035,1.12)
            box('406d66',(a+b)/2,y+d*.102,.085,b-a,.026,.17)
            box('63988f',(a+b)/2,y,1.394,b-a,.187,.034)
            group='Full height'
            box('fff9ed',(a+b)/2,y,(H+1.39)/2,b-a,.158,H-1.39)
        group='Full height'
        box(PAPER,x,y,(H+2.55)/2,1.31,.16,H-2.55)
        group='Door frames'
        for k in (-1,1):
            box('bb7749',x+.65*k,y,1.24,.095,.245,2.48)
        box('bb7749',x,y,2.48,1.4,.245,.14)
        box('188577',x+d*.97,y+.109*d,2.17,.48,.1,.30)
        box(WHITE,x+d*.97,y+.167*d,2.17,.31,.014,.085)
        # Open leaf inside the room
        box('ebbf80',x+.63*d,y-.73*d,1.19,.072,1.22,2.38)
        box('5f8390',x+.63*d,y-.73*d,1.61,.073,.65,.8)
        box(steel,x+.63*d,y-1.18*d,1.04,.19,.16,.044)
    group='West wall'
    box(PAPER,0,10.5,.68,.18,3,1.36)
    group='Full height'
    box('faf3df',0,10.5,2.68,.18,3,2.64)
    # Cut along the corridor at x=11; for the eye view show its continuation.
    box('e9ede5',W+6,10.5,-.07,12,3,.14)
    for y in (cy,cy1):
        box(PAPER,W+6,y,2,12,.16,4)
        box('8fbcb3',W+6,y,.5,12,.21,1)
        for i in range(3):
            box('c68f58',W+2+i*4,y,1.22,1.25,.22,2.44)
            box('91bdc5',W+2+i*4,y,1.61,.75,.24,.8)
    box(PAPER,W+12,10.5,2,.2,3,4)
    box('aed4df',W+11.89,10.5,2,.08,2.4,2.7)
    box('fefdfa',11.5,10.5,4.08,23,3,.16)
    for i in range(7):
        box('ffffff',1.4+i*3.34,10.5,3.81,1.85,.4,.15)
    # Use the model's outer opening coordinates; mullions and finishes are added.
    for face in school:
        if face.space not in (south,north) or face.kind not in ('FixedWindow','Door'):
            continue
        l,b,z,r,t,h=face.bounds
        l-=x0;r-=x0
        def pane(col, at, width, bottom, top, thick):
            px,py=(l,at) if l==r else (at,b)
            w,d=(thick,width) if l==r else (width,thick)
            box(col,px,py,(top+bottom)*.5,w,d,top-bottom)
        a,c=(b,t) if l==r else (l,r)
        group='Windows'
        if face.kind=='Door':
            pane('ac7847',(a+c)/2,c-a,0,1.25,.17)
            pane('6b8b8b',(a+c)/2,(c-a)*.68,.72,1.15,.18)
        else:
            pane(PAPER,(a+c)/2,c-a,0,z,.18)
            pane('9ac6d3',(a+c)/2,c-a,z,z+.49,.065)
            pane(steel,(a+c)/2,c-a,z+.47,z+.53,.094)
            for i in range(round(c-a)+1):
                pane(WHITE,a+i*(c-a)/round(c-a),.061,z,z+.5,.12)
        group='Full height'
        pane(PAPER,(a+c)/2,c-a,h,H,.18)
        pane('b9d7e1',(a+c)/2,c-a,z+.5,h,.045)
    classroom('101',0,'639e97')
    classroom('102',cy1,'628eae')
    group='Obstructions'
    l,b,r,t=LOCKER
    box('647f81',(l+r)/2,(b+t)/2,1.00,r-l,t-b,2)
    for i in range(5):
        for j in (0,1):
            xc=l+.19+i*.38
            box('d4e5df',xc,t+.005,.54+.965*j,.36,.016,.933)
            box('628279',xc+.10,t+.02,.48+.97*j,.035,.04,.13)
            for a in range(3):
                box('73958f',xc,t+.021,.83+.048*a+.963*j,.19,.018,.022)
    group='Notices'
    box(WOOD,4.5,11.87,1.78,3.04,.093,1.12)
    box('266b6f',4.5,11.803,1.78,2.92,.082,1.)
    for j in range(7):
        box(rng.choice(('edc26f','f1ede5','e7ae80')),3.3+j*.397,11.746,1.82+.09*(j%2),.32,.04,.42)
    for key,(pos,goal,_) in CAMERAS.items():
        group='Mounts'
        tube(steel,(pos[0],pos[1],2.9),(pos[0],pos[1],3.56),.038)
        tube(WHITE,(pos[0],pos[1],2.95),(pos[0],pos[1],3.055),.16,18)
        tube('23373f',(pos[0],pos[1],2.80),(pos[0],pos[1],2.95),.136,18)
        group='Full height'
        tube(steel,(pos[0],pos[1],3.56),(pos[0],pos[1],4),.038)


def tree(x,y,s):
    tube('8e6548',(x,y,.08),(x,y,s*2.15),.175*s,7,.68)
    hue=rng.choice([('317557','4e9461','88b765'),('577f42','82aa53','aed16a'),
                    ('30725b','4b936e','7dae7b'),('577744','8fa953','c4cb66')])
    for j in range(3):
        a,b=x+cos(j*2.18)*s*.63,y+sin(j*2.18)*s*.63
        k=(2.65+j*.48)*s
        r=s*rng.uniform(1.08,1.52)
        tube(hue[0],(a,b,k-r*.91),(a,b,k),r*.50,7,2)
        tube(hue[1],(a,b,k),(a,b,k+r*.68),r,7,.78)
        tube(hue[2],(a,b,k+r*.68),(a,b,k+r*1.04),r*.78,7,.33)


def building(model,ox,oy,apartment=False):
    global group
    # The apartment file has one representative middle floor, placed twice.
    group='Apartment '+str(ox) if apartment else 'Primary school'
    for face in model:
        for dz in ([0,3.04785] if apartment and face.space.startswith('M ') else [0]):
            x,y,z,u,v,h=face.bounds
            x+=ox; u+=ox; y+=oy; v+=oy; z+=dz; h+=dz
            if face.kind=='Floor':
                top=z+3.04785 if apartment else H
                facade='e4dacf' if apartment else 'f6eee1'
                trim='9d7564' if apartment else 'c97856'
                for col,base,ht,e in ((facade,z,top-z,0),(trim,z,.53,.08),('fefaf2',top-.37,.35,.3)):
                    box(col,(x+u)/2,(y+v)/2,base+ht/2,u-x+e,v-y+e,ht)
                if apartment and z<9:continue
                box('788591' if apartment else '6b828b',(u+x)/2,(y+v)/2,top+.07,u-x,v-y,.16)
                for py in (y,v):
                    box('f6f1dd',(u+x)/2,py,top+.24,u-x+.22,.20,.33)
                for px in (x,u):
                    box('f6f1dd',px,(y+v)/2,top+.24,.20,v-y+.22,.33)
                if u-x>8 and v-y>6:
                    for k in range(3):
                        box('cad3cd',x+1.3+k*1.46,y+1.35,top+.44,1.1,1.49,.6)
                        tube('788789',(x+1.3+k*1.46,y+1.35,top+.74),(x+1.3+k*1.46,y+1.35,top+.8),.42)
                if not apartment and u-x>26:
                    for i in range(7):
                        for j in range(2):
                            box('36536a',u-4.5-i*3.77,v-2.7-j*2.05,top+.32,3.6,1.87,.18)
            if face.kind in ('FixedWindow','Door'):
                door=face.kind=='Door'
                box('bd875a' if door else '406179',(x+u)/2,(y+v)/2,(z+h)/2,u-x+.15,v-y+.15,h-z)
                box('fbf4d8',(x+u)/2,(y+v)/2,h,u-x+.56,v-y+.56,.115)
                n=max(1,round((u-x+v-y)/1.63))
                for i in range(n+1):
                    box('f8ebd6',x+(u-x)*i/n,y+(v-y)*i/n,(z+h)/2,.21,.21,h-z)


def community():
    global group
    group='Community'
    box('79948e',-9,43,-.66,152,150,.92)
    box('dce1cc',-9,43,-.14,152,150,.3)
    box('8fb87c',-11,43,.034,144,144,.05)
    box('dcdacf',-12,41,.058,109,87,.12)
    for b in (21,51):
        box('90bf79',-34,b+4.9,.136,64,6.7,.05)
        for x in range(-61,-2,6):
            tree(x,b+5,rng.uniform(.60,.91))
    for y in (-18,92):
        box('eae4d6',-9,y,.077,152,13,.12)
        box('81898d',-9,y,.146,152,8.6,.08)
        for x in range(-83,67,6):
            box('fcefc2',x,y,.194,2.8,.16,.025)
        for x in (-72,53):
            for j in range(9):
                box('f8f6e8',x,y-3.5+j*.9,.205,4.1,.38,.03)
    for x in (-72,53):
        box('f1e9d7',x,36,.08,10,98,.13)
        box('81898d',x,36,.157,6.5,99,.05)
        for y in range(-10,86,6):
            box('fcefc2',x,y,.202,.16,2.7,.034)
    for x in (-80,45,62):
        for y in range(-9,86,6):
            tree(x,y,rng.uniform(.8,1.22))
    for x in range(-62,43,6):
        for y in (-9,86):
            if not -1<x<19:
                tree(x,y,rng.uniform(.77,1.16))
    for y in (-4,84):
        box('dbd7c8',-12,y,.165,108,2,.09)
    for x in (-53,-47,-36,-29,-22,31,39):
        box('f0dfc2',x,-5,.16,1.7,8,.07)
    box('e8dac0',8,-6,.16,18,12,.09)
    for x in (1,15):
        box('bd6844',x,-9,1.97,1.36,1.8,3.82)
    box('cf9265',8,-9,4.02,15.8,2.55,.72)
    for x in (7.1,11.6):
        box('dce2db',x,-4,3,1.04,5.5,.26)
        for y in (-6,-2):
            box('9e8166',x,y,1.5,.26,.25,2.92)
    group='Vehicles'
    for x,y in ((-28,94),(-49,-16),(25,-20),(10,94),(35,90),(5,-16)):
        box('53616b',x,y,.46,3.98,1.74,.55)
        box(rng.choice(['f4f4ea','467484','d68163']),x,y,.79,4.34,1.86,.56)
        box('46616a',x,y,1.24,2.91,1.70,.52)
        box('f2eeea',x,y,1.55,2.45,1.58,.13)
    building(school,0,0)
    for x in (-81,-31,19):
        # Leave a narrow courtyard between the three housing blocks.
        building(apartments,x,99,True)
