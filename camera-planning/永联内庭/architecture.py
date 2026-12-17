"""Yonglian study. Local axes in metres, z=0 at the illustrative teaching level.
Only the ordering of the courtyard wings and round roof comes from the campus diagram.
Spans, openings, finish, furnishings and level heights are design hypotheses.
"""
from math import sin, cos, pi, sqrt, radians
from collections import defaultdict
from random import Random
from mathutils import Vector

rng = Random(67)
batches=defaultdict(lambda:([],[],[]))
labels=[]
lights=[]
g='Campus'
white='f3f2ed'; pale='dadbd5'; metal='36474e'; iron='273b43'; cap='718088'; stone='87908d'
pine='207669'; teal='164f50'; brass='b38d50'; cream='ffe7b8'; wood='oak'; walnut='teak'
glass='glazing';lit='light';wall='plaster';floor='terrazzo';accent='ca734e'
S=9
H=4
near=(9,18)


def mesh(c,xyz,faces):
    v,f,m=batches[g]
    n=len(v)
    v.extend(xyz)
    f.extend(tuple(n+t for t in poly) for poly in faces)
    m.extend([c]*len(faces))


def box(c,x,y,z,a,b,h,angle=0):
    X,Y=cos(angle),sin(angle)
    mesh(c,[(x+i*a*X-j*b*Y,y+i*a*Y+j*b*X,z+k*h)
            for k in (-.5,.5) for i,j in ((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))],
         [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])


def rod(c,a,b,r,n=8,end=None):
    a,b=Vector(a),Vector(b)
    axis=(b-a).normalized()
    u=axis.orthogonal().normalized()
    v=axis.cross(u)
    pts=[p+rad*(cos(i*2*pi/n)*u+sin(i*2*pi/n)*v) for p,rad in [(a,r),(b,end or r)] for i in range(n)]
    mesh(c,pts,[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(reversed(range(n))),tuple(range(n,n*2))])


def sign(word,p,sz,col=white,side='north'):
    labels.append((g,word,p,sz,col,side))


def rail(x,y,z,L,along=False,simple=False):
    def at(t,k):return (x,y+t,z+k) if along else (x+t,y,z+k)
    for h,rad,col in [(1.2,.047,metal),(1.12,.022,cap),(.155,.021,metal)]:
        rod(col,at(0,h),at(L,h),rad,10)
    count=round(L/(.23 if simple else .12))
    for i in range(count+1):
        t=i*L/count
        post=i%10==0 or i==count
        box(metal,*at(t,.6 if post else .64),.044 if post else .02,.052 if post else .02,1.18 if post else .975)


def window(x,y,z,length,height,n,material,outer=False):
    box(material,x,y,z,length,.016,height)
    for i in range(n+1):
        box(metal,x-length/2+i*length/n,y,z,.052,.089,height+.04)
    for k in (-height/2,height/2,.23*height):
        box(metal,x,y,z+k,length+.05,.086,.055)
    if not outer:
        for i in range(1,n,2):
            box(cap,x-length/2+(i+.035)*length/n,y,z-.15*height,.021,.093,.74*height)
    box(pale,x,y,z-height/2-.062,length+.22,.29,.107)


def foliage(x,y,s,pot=False):
    z=0 if pot else -3.46
    if pot:
        rod('b7aca0',(x,y,z),(x,y,z+.59*s),.22*s,18,.3*s)
        rod('544938',(x,y,z+.585*s),(x,y,z+.605*s),.28*s,18)
        z+=.55*s
    for i in range(40 if pot else 15):
        t=rng.uniform(0,2*pi)
        L=rng.uniform(.38,1.19)*s
        r=rng.uniform(.22,.53)*s
        w=rng.uniform(.04,.107)*s
        color=rng.choice(('265935','568b49','729f4d','366e40','90b449'))
        mid=Vector((x+r*.76*cos(t),y+r*.76*sin(t),z+L*.88))
        p=Vector((-w*sin(t),w*cos(t),-.035*s))
        q=Vector((w*sin(t),-w*cos(t),-.035*s))
        mesh(color,[(x,y,z),mid+p,mid,mid+q,(x+r*cos(t),y+r*sin(t),z+L)],[(0,1,2),(2,1,4),(0,2,3),(3,2,4)])


def tree(x,y,r):
    a=(x,y,-3.85)
    b=(x+.23,y-.13,-3.85+3.4*r)
    rod('685341',a,b,.23*r,11,.115*r)
    for n in range(11):
        t=2.4*n
        R=(.7+n%4*.5)*r
        c=Vector((b[0]+R*cos(t),b[1]+R*sin(t),b[2]+(1.0+3.3*(n/11))*r))
        rod('685341',(x,y,b[2]-.45),c,.096*r,7,.034*r)
        for i in range(5):
            off=Vector((rng.uniform(-1,1),rng.uniform(-1,1),rng.uniform(-.26,1.05)))*r
            d=c+off
            rod('76604b',c,d,.031*r,5,.012*r)
            for j in range(44):
                a=d+Vector((rng.uniform(-.77,.77),rng.uniform(-.75,.75),rng.uniform(-.59,.71)))*r
                l=Vector((rng.uniform(-.4,.4),rng.uniform(-.39,.39),rng.uniform(-.17,.22)))*r
                w=Vector((-l.y*.44,l.x*.44,rng.uniform(-.07,.09)))
                mesh(rng.choice(('427045','61874a','769d4a','97b64f','93b947','a7bd55')),
                    [a,a+l*.49+w,a+l,a+l*.52-w],[(0,1,2),(0,2,3)])


def chair(x,y):
    shell=rng.choice(('628d92','517f7f','699493'))
    for t in (-1,1):
        yy=y+t*.199
        rod(cap,(x-.19,yy,.042),(x+.186,yy,.042),.017)
        for dx in (-.17,.17):
            rod(steel,(x+dx,yy,.02),(x+dx*.77,yy,.42),.014)
            box(iron,x+dx,yy,.019,.06,.051,.037)
        rod(steel,(x+.137,yy,.41),(x+.219,yy,.74),.013)
    box(shell,x,y,.437,.395,.464,.042)
    box(shell,x+.218,y,.713,.045,.483,.217)
    box('376061',x+.195,y,.764,.004,.146,.024)


steel='93a4a6'
def desk(x,y):
    for j in (-1,1):
        yy=y+j*.274
        box(iron,x,yy,.04,.414,.057,.052)
        box(steel,x,yy,.375,.05,.05,.66)
        box(metal,x,yy,.219,.06,.06,.37)
    box('81979a',x,y,.558,.45,.63,.038)
    box('738c8c',x-.213,y,.637,.034,.635,.16)
    box(wood,x,y,.744,.498,.676,.053)
    box('a97c54',x-.181,y,.771,.015,.33,.004)
    if rng.random()<.6:
        yy=y+.071
        box(white,x,yy,.786,.31,.232,.028)
        box(rng.choice(('659baa','dba357','e2e2ce','669981')),x,yy,.802,.313,.235,.005)
        box(cream,x-.058,yy,.806,.048,.165,.005)
    chair(x+.42+rng.uniform(-.07,.12),y)


def blackboard(x):
    box(wood,x+1.03,4,.1,1.84,6.1,.196)
    box(walnut,x+1.96,4,.14,.06,6.1,.085)
    box('d9dbd4',x+.176,4,1.93,.14,5.92,1.79)
    box('1e4138',x+.262,4,1.93,.052,5.78,1.70)
    box(iron,x+.314,4,1.94,.078,2.51,1.57)
    box('163137',x+.363,4,1.94,.02,2.43,1.49)
    for k in (-1,1):
        box(steel,x+.315,4+2.14*k,1.93,.036,.024,1.71)
    box(metal,x+.336,4,1.08,.178,5.85,.054)
    box(white,x+.36,3.6,1.127,.032,.15,.026)
    box(walnut,x+1.44,4,.656,.67,1.68,.93)
    box(wood,x+1.44,4,1.149,.77,1.78,.076)
    for j in range(18):
        box(wood,x+1.79,3.19+j*.094,.66,.046,.032,.8)
    box(metal,x+1.33,4.23,1.358,.06,.59,.352)
    box(iron,x+1.33,4.23,1.209,.31,.36,.06)
    for y in (.8,7.21):
        box('b9b6a9',x+.18,y,2.89,.22,.34,.51)
        box(metal,x+.307,y,2.89,.03,.31,.47)
    sign('好  学     ·     善  思',(x+.139,4,3.19),.29,'953b32','east')
    for y in (2.3,5.7):
        rod(metal,(x+.29,y,2.9),(x+.89,y,3.13),.023)
        box(white,x+.89,y,3.12,.165,2.43,.091)
        box(lit,x+.89,y,3.066,.134,2.39,.019)


def room(x):
    global g
    g='Room '+str(x)
    # Window side, curtain stacks, plaster reveals and skirting.
    window(x+4.5,.015,1.96,7.95,2.16,10,glass)
    box(wall,x+4.5,0,.436,9,.23,.87)
    box(wall,x+4.5,0,3.38,9,.23,.69)
    box(stone,x+4.5,.12,.072,9,.033,.142)
    for a in (.22,8.78):box(wall,x+a,0,1.97,.47,.23,2.25)
    for a in (.44,4.45,8.44):
        for i in range(11):
            box(('708f98','88a6ac','9db4b6')[i%3],x+a+i*.043,.206+.044*sin(i*1.9),1.89,.074,.11,2.85)
    box(wall,x,4,1.84,.22,8,3.7)
    box('d5dfd8',x+.115,4,.56,.015,8,1.11)
    box(stone,x+.12,4,.07,.018,8,.14)
    blackboard(x)
    for i in range(15):
        for j in range(5):
            box(rng.choice(('e0c7a4','ddc19d','e8ceaa','e2c7a5')),x+.3+.6*i,.8+1.6*j,-.033,.596,1.596,.066)
    g='Furniture '+str(x)
    for i in range(5):
        for j in range(6):
            desk(x+2.61+i*1.125,.95+.945*j+.51*(j//2))
    box(walnut,x+8.53,4,.602,.45,5.16,1.205)
    for j in range(14):
        for k in range(3):
            y=1.6+j*.367
            box(wood,x+8.265,y,.217+.389*k,.084,.351,.367)
            box('745943',x+8.215,y+.11,.234+.389*k,.022,.026,.108)
    box(wood,x+8.57,4,1.22,.66,5.35,.064)
    box('7a9381',x+8.849,4,2.138,.09,4.98,1.48)
    for j in range(9):
        for k in range(2):
            box(rng.choice(('ded5a5','e8ba9e','f1e5c8','9ec3ca')),x+8.78,2.1+j*.48,1.835+.62*k,.025,.34,.48)
    foliage(x+.69,.64,.92,True)
    foliage(x+8.43,7.47,.68,True)
    g='Ceiling'
    box('f9f9f3',x+4.5,4,3.681,8.92,8,.048)
    for i in range(12):
        box('d2d4cb',x+.75*i,4,3.65,.014,7.96,.013)
    for i in range(10):
        box('d2d4cb',x+4.5,.8*i,3.65,9,.014,.013)
    for i in range(3):
        for j in range(3):
            X,Y=x+2.45+i*2.34,1.48+2.53*j
            for t in (-.48,.48):rod(steel,(X+t,Y,3.64),(X+t,Y,3.21),.01)
            box(white,X,Y,3.17,1.43,.315,.095)
            box(lit,X,Y,3.114,1.39,.302,.021)
            lights.append(((X,Y,3.084),22,1.42))
    for y in (2.6,5.25):
        rod(white,(x+4.22,y,3.59),(x+4.22,y,3.073),.022)
        rod(white,(x+4.22,y,3.05),(x+4.22,y,2.945),.136,18)
        for k in range(3):
            a=k*pi*2/3
            box(white,x+4.22+.383*cos(a),y+.383*sin(a),3,.63,.108,.021,a)


def entry(x,room_no):
    global g
    for dx in (1.06,7.94):
        q=x+dx
        for k in (-1,1):
            box(iron,q+k*.623,8,1.43,.079,.264,2.86)
            box(walnut,q+k*.623,8.149,1.27,.094,.052,2.54)
        box(wood,q,8.045,1.19,1.17,.082,2.37)
        box(walnut,q,8.098,.136,1.16,.017,.27)
        for k in (-1,1):
            box(walnut,q+.254+k*.156,8.1,1.59,.029,.024,.97)
        box('526266',q+.254,8.1,1.59,.29,.03,.96)
        box(iron,q,8,2.43,1.35,.23,.069)
        box('7a9292',q,8,2.68,1.18,.057,.41)
        box(iron,q,8,2.923,1.36,.23,.064)
        box(metal,q+.414,8.111,.98,.066,.067,.241)
        rod('b9afa2',(q+.421,8.18,1.014),(q+.25,8.18,1.014),.022)
        box('b0ab9e',q,8,.023,1.24,.31,.04)
        box(cream,q,8.16,2.636,.64,.056,.254)
        sign(room_no,(q,8.2,2.631),.149,teal)
    # Wood reveals next to the door hold the projecting identification sign.
    for i in range(5):
        box(walnut,x+1.74+.071*i,8.118,1.485,.043,.072,2.97)
    box(teal,x+1.91,8.511,2.641,.078,.73,.45)
    box(brass,x+1.91,8.512,2.428,.081,.74,.032)
    sign(room_no,(x+1.96,8.535,2.654),.216,white,'east')
    sign(room_no,(x+1.86,8.535,2.654),.216,white,'west')


def passage():
    global g
    for x in near:room(x)
    g='Partition'
    box(wall,27,4.01,1.84,.21,8,3.68)
    for i,x in enumerate(near):
        for a,b in [(0,.43),(1.69,7.31),(8.57,9)]:
            X=x+(a+b)/2
            if b-a>2:
                box(wall,X,8,.631,b-a,.211,1.26)
                box(wall,X,8,3.26,b-a,.211,.87)
                window(X,8,2.046,5.56,1.55,6,glass)
                box(wood,X,8.17,1.209,b-a,.07,.055)
                box('b2c8bc',X,8.109,.611,b-a,.028,1.092)
                for j in range(10):box('7d9287',x+1.82+.589*j,8.131,.651,.006,.012,.985)
            else:box(wall,X,8,1.845,b-a,.211,3.69)
            box(stone,X,8.115,.079,b-a,.025,.158)
        for p in (1.06,7.94):box(wall,x+p,8,3.32,1.26,.211,.741)
        entry(x,str(201+i))
    for i in range(31):
        x=8.98+i*.6
        for j in range(5):box(floor,x,8.374+.601*j,-.039,.596,.597,.078)
    for y in (8.46,10.94):
        box('3e7063',18,y,.004,18.3,.118,.01)
        box('ae8b57',18,y+.085,.004,18.3,.012,.01)
    for i in range(5):
        x=9+4.5*i
        box(wall,x,11.13,1.802,.46,.48,3.61)
        box('888f89',x,11.13,.18,.488,.52,.36)
        for k in range(3):box('bdbbb1',x,10.88,.5+k*.041,.46,.032,.012)
        if i!=4:
            box('d7d8d1',x+2.25,11.17,.068,4.5,.29,.136)
            rail(x,11.155,0,4.5)
    # Accent at the junction and a built-in reading bench under the windows.
    box(walnut,14,8.413,.222,3.1,.486,.411)
    for i in range(5):box(wood,14,8.22+i*.096,.444,3.18,.085,.043)
    for x in (12.02,15.99,26.76,8.91):foliage(x,8.48,.942,True)
    g='Ceiling'
    for j in range(24):
        box(wood,18,8.2+j*.122,3.451,18.23,.09,.169)
    for j in range(4):
        X=11.25+j*4.5
        box(wall,X-2.25,9.63,3.427,.38,3.48,.55)
        for y in (8.83,10.31):
            box(iron,X,y,3.332,3.5,.113,.094)
            box(lit,X,y,3.275,3.49,.076,.02)
        lights.append(((X,9.28,3.239),19,2.25))
    box(wall,18,11.18,3.54,18.4,.43,.84)
    box('afb4b1',18,11.18,3.095,18.4,.45,.065)


def wing(y,lvl,main=False):
    global g
    z=lvl*4
    g='Wings'
    if main and lvl>0:g='Upper'
    if main and lvl==0:g='Level'
    box('d3d5d1',22.5,y+5.64,z-.218,45.2,11.48,.288)
    if main and lvl==0:
        for t in (4.5,36):box(floor,t,9.6,z-.036,9 if t==4.5 else 18,3.44,.072)
    else:
        box('f2f1e9',22.5,y+5.64,z-.036,45.2,11.48,.072)
    box('647077',22.5,y-.151,z-.19,45.26,.12,.38)
    box('6e7474',22.5,y+11.45,z-.17,45.24,.087,.35)
    for i in range(5):
        x=i*9
        if main and lvl==0 and x in near:continue
        box(wall,x+4.5,y+4,z+1.82,8.99,7.98,3.67)
        shade=rng.choice(('40545a','4d6367','587476','596b72','48585f'))
        window(x+4.5,y-.045,z+1.96,7.83,2.1,9,shade,True)
        for k in range(4):box('77878b',x+1.5+k*1.88,y-.116,z+2.68,1.42,.012,.16)
        box(white,x,y-.1,z+1.83,.48,.525,3.67)
        window(x+4.5,y+8.04,z+2.05,5.29,1.58,6,shade,True)
        for k in (1.06,7.94):
            box(wood,x+k,y+8.037,z+1.19,1.24,.119,2.39)
            box(iron,x+k+.31,y+8.112,z+1.52,.28,.035,.91)
        for j in (0,4.5):
            box(white,x+j,y+11.13,z+1.816,.463,.51,3.69)
            if not (main and lvl in (0,1) and x==27 and j==0):
                rail(x+j,y+11.17,z,4.5,simple=True)
            box('dddcd6',x+j+2.25,y+11.16,z+3.38,4.5,.44,.57)
    box(white,45,y+11.13,z+1.81,.46,.5,3.67)


def link(x,y,lvl):
    z=lvl*4
    box(pale,x,y+21.16,z-.2,3.6,20.2,.4)
    for k in range(5):
        for side in [-1,1]:
            u=x+1.6*side
            box(wall,u,y+11.36+k*4,z+1.82,.34,.44,3.7)
            rail(u,y+11.36+k*4,z,4,True,True)
            box(cap,u,y+13.36+k*4,z+3.53,.25,4,.34)


def yard():
    global g
    g='Garden'
    box('d7d6c5',22,39,-4.45,76,163,.54)
    for n in range(3):
        y=n*31
        box('d3cfc0',22.5,y+21,-4.11,45,20,.182)
        for j in range(45):
            box('cacabb',j+.5,y+21,-4.006,.988,20,.02)
        for a in (9.4,22.5,35.6):
            for b in (17,25.3):
                box('b4afa0',a,y+b,-3.81,11,5.62,.39)
                box('e1d8be',a,y+b,-3.59,11.19,5.77,.113)
                box('7e9d56',a,y+b,-3.51,10.61,5.21,.114)
                for i in range(10):
                    X=a-4.67+i*1.04
                    rod('467257',(X,b+y-2.03,-3.5),(X,b+y-2.03,-3.05),.55,8,.42)
                if n==0:
                    for j in range(27):foliage(a-4.92+j*.37,b+y-1.77,.52)
            if n==0:tree(a+1.4,17.75,1.24)
            for j in range(4):
                box(wood,a+1.65,b+y-2.43+j*.112,-3.493,3,.1,.085)
        for x in (14.1,28.46):
            if n==0:tree(x,25.78,1.45)
    # Four parallel bars and three open courts. Only one section has interior detail.
    for i in range(4):
        for j in range(-1,3):
            wing(31*i,j,i==0)
            if i<3:
                g='Links'
                for x in (1.61,43.39):link(x,31*i,j)
        g='Upper' if i==0 else 'Wings'
        box('505a60',22.5,31*i+5.61,11.94,45.7,12.39,.51)
        if i<3:
            for x in (1.61,43.39):
                box('667681',x,31*i+21,11.96,4.02,20.1,.4)
        g='Stair towers'
        for x in (1,44):
            box(white,x,31*i+3.9,4.33,4.27,9.22,16.62)
            box('42565c',x,31*i-.76,4.2,2.86,.24,16)
            for j in range(12):
                box(steel,x,31*i-.91,-3.65+1.3*j,2.89,.064,.069)
    g="Atrium"
    for t in (2.2,42.8):box(pale,t,-4,1.83,3.6,9,11.67)
    box('dfddd6',22.5,-20,1.91,44.79,24.13,11.84)
    for x in (2.6,42.4):
        box('565f64',x,-20,8.06,5.3,24.5,.441)
    for i in range(13):
        box('40545c',3.04+i*3.25,-32.18,1.8,3.05,.3,10.67)
        box(white,4.67+i*3.25,-32.42,1.85,.245,.95,11.68)
    for j in range(7):
        r=9.4*cos(j*pi/14)
        z=7.94+3.3*sin(j*pi/14)
        rr=9.4*cos((j+1)*pi/14)
        zz=7.94+3.3*sin((j+1)*pi/14)
        rod('628091',(22.5,-20,z),(22.5,-20,zz),r,36,max(.02,rr))
        for i in range(18):
            a=2*pi*i/18
            def v(R,Z,A=a):return (22.5+R*cos(A),-20+R*sin(A),Z+.07)
            rod(iron,v(r,z),v(rr,zz),.074,5)
            rod(iron,v(r,z),v(r,z,a+pi/9),.041,5)
    g='Gallery'
    # Replace a static bay with a stair landing for the working hypothesis.
    for j in range(13):
        box('c9cbbf',28.6,11.38+j*.292,.079+j*.153,2.2,.294,.153)
        box(stone,28.6,11.237+j*.292,.148+j*.153,2.21,.026,.024)
    box(pale,29.74,15.91,1.9,4.5,1.86,.18)
    for i in range(13):
        box('c9cbbf',30.9,14.87-i*.292,2.08+i*.153,2.26,.294,.153)
    for x in (27.48,29.72):
        rod(metal,(x,11.28,1.23),(x,15.07,3.22),.041)
        for i in range(13):
            u=11.38+i*.292
            rod(metal,(x,u,.13+i*.153),(x,u,1.289+i*.153),.021)
    for x in (27.44,32.05):
        box(white,x,14.06,-.044,.31,5.95,8.12)
    box(teal,29.72,16.82,1.77,4.72,.22,4.48)
    sign('02',(28.61,16.68,3.017),.76,white,'south')
    sign('教学区',(30.84,16.68,3.04),.302,white,'south')


yard()
passage()

def pergola():
    # Photograph in the 2019 village article. Length and location are illustrative.
    global g
    g='Pergola'
    timber='33403a'
    bark='605135'
    foliage_colors=('30572d','536e34','698b32','83a13a','668e47')
    def vine(p,phase):
        x,y,z=p
        for i in range(15):
            t=phase+2.4*i
            b=Vector((x+rng.uniform(-.23,.23),y+rng.uniform(-.32,.32),z+rng.uniform(-.16,.17)))
            l=Vector((.21*cos(t),.21*sin(t),rng.uniform(-.19,.06)))
            w=Vector((-.061*sin(t),.061*cos(t),.023))
            mesh(rng.choice(foliage_colors),[b,b+l*.46+w,b+l,b+l*.46-w,b+l*.55+Vector((0,0,.037))],
                 [(4,1,0),(4,2,1),(4,3,2),(4,0,3)])
    for i in range(33):
        for j in range(3):box('bdb7ab',6.5+i,20.28+j,-3.973,.994,.993,.059)
    for j in (-1,1):
        y=21.28+j*1.48
        box(timber,22.5,y,-1.092,33.68,.18,.24)
        for n in range(11):
            x=6.5+n*3.2
            box(timber,x,y,-2.52,.233,.237,2.99)
            box('625c51',x,y,-3.75,.285,.295,.43)
            for u in (-1,1):
                rod(timber,(x,y,-1.68),(x+.51*u,y,-1.18),.052,5)
            if (n+j)%3:
                last=(x+.135,y,-3.99)
                for i in range(15):
                    p=(x+.2*cos(i*.62),y+.2*sin(i*.62),-3.8+i*.207)
                    rod(bark,last,p,.037,6)
                    if i>6:vine(p,i)
                    last=p
            if n<10:
                for i in range(9):vine((x+i*.372,y,-.992-rng.random()*.34),i)
                if j==1 or n%3==0:
                    for k in range(5):box('93836a',x+1.6,y-.1*j-k*.091*j,-3.496,3.14,.083,.068)
                    for q in (.42,2.78):box(timber,x+q,y-.28*j,-3.746,.106,.406,.427)
    for i in range(68):
        x=5.75+i*.496
        box(timber,x,21.28,-.936,.119,3.68,.131)
        for j in range(4):
            if rng.random()<.86:vine((x,19.84+.872*j,-.839),j)
    g='Garden'
    for x in [4.75,39.8,54,-10]:
        tree(x,-4,1.2)
    for i in range(8):
        box(pale,5.5+i*4.64,-7.91,2.14,.22,.26,11.96)
        for z in (-2,2,6):
            window(7.75+i*4.64,-7.94,z,3.79,2.23,4,'526c70',True)
    g='Level'
    # A noticeboard on the end return beyond the two rooms.
    box(wall,1.51,9.68,1.836,.21,3.2,3.69)
    for j in range(16):box(wood,1.689,8.18+j*.064,1.81,.103,.048,3.61)
    box(teal,1.695,10.18,1.815,.15,2.028,3.607)
    sign('02',(1.795,10.14,2.32),.83,white,'east')
    sign('教学区',(1.795,10.14,1.76),.248,'ffdcb1','east')

pergola()

def rooflines():
    global g
    g='Stair towers'
    for i in range(4):
        y=i*31
        for side,x in [(-1,-1.16),(1,46.16)]:
            box('36474e',x,y+4,4,.09,4.08,15.92)
            for j in range(4):
                box(white,x+.05*side,y+4,j*4-3.76,.25,4.25,.59)
                box(cap,x+.07*side,y+4,j*4-1.65,.15,4.12,.081)
                for v in range(5):
                    box(a_steel,x+.08*side,y+2.04+v*.983,j*4-1.81,.105,.051,3.55)
        # Shallow folded roofs spanning each wing.
        mesh('414953',[(2.95,y-.52,12.2),(42.05,y-.52,12.2),(42.05,y+11.77,12.2),(2.95,y+11.77,12.2),
                       (2.95,y+5.64,13.43),(42.05,y+5.64,13.43)],[(0,1,5,4),(4,5,2,3),(0,4,3),(1,2,5)])
        for k in range(42):
            q=3+k*.95
            for t in (-1,1):
                rod('60676c',(q,y+5.64,13.455),(q,y+5.64+t*6.12,12.24),.032,5)
        if i>0:
            for x in (10.7,23.4,36.76):
                for n in range(3):
                    rod('507b3c',(x+n-1,y+17,-3.47),(x+n-1,y+17,-2.08-n*.38),1.35,9,.73)
    g='Section base'
    box('d8d6cb',18,5.57,-.19,18.63,11.71,.241)

a_steel='96a6a4'
rooflines()
