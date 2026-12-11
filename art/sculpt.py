"""Generate the PETUHON monument. Coordinates are in sculpture space, Y up."""
from pathlib import Path
import math
import struct
import random

import numpy as np

rng = random.Random(37)
verts = bytearray()
pi = math.pi
bronze = (133, 129, 99)
wing = (108, 116, 95)
hackle = (159, 151, 114)
crest = (150, 128, 93)
gold = (184, 159, 107)
stone = (91, 101, 83)
dark = (54, 60, 47)


def normalize(v):
    return v / max(np.linalg.norm(v), 1e-10)


def skin(rings, color, faceting=.18):
    """Join closed cross-sections, mixing carved planes with smooth normals."""
    points = np.array(rings)
    rows, cols = points.shape[:2]
    normals = np.zeros_like(points)
    faces = []
    for i in range(rows-1):
        for j in range(cols):
            k = (j+1) % cols
            for face in [((i,j),(i+1,j),(i+1,k)), ((i,j),(i+1,k),(i,k))]:
                a,b,c = (points[t] for t in face)
                normal = np.cross(b-a,c-a)
                for t in face: normals[t] += normal
                faces.append((face,normalize(normal)))
    for face, flat in faces:
        for t in face:
            pos = np.rint(points[t]*4096).astype(int)
            n = normalize(normalize(normals[t])*(1-faceting)+flat*faceting)
            verts.extend(struct.pack('<3h3b3B', *pos, *np.rint(n*127).astype(int), *color))


def profile(rows, color, sections=32):
    # Each horizontal ellipse has its own centre and two independent radii.
    rings = []
    for y,x,z,rx,rz in rows:
        rings.append([(x+rx*math.cos(j*2*pi/sections), y, z+rz*math.sin(j*2*pi/sections)) for j in range(sections)])
    skin(rings,color)


def ellipsoid(center, radii, color, tilt=0):
    rings=[]
    for i in range(15):
        lat = -pi/2 + pi*i/14
        ring=[]
        for j in range(26):
            az=2*pi*j/26
            x,y,z=np.array(radii)*[math.cos(lat)*math.cos(az),math.sin(lat),math.cos(lat)*math.sin(az)]
            ring.append(np.array(center)+[x*math.cos(tilt)-y*math.sin(tilt),y*math.cos(tilt)+x*math.sin(tilt),z])
        rings.append(ring)
    skin(rings,color)


def sweep(controls, width, thickness, color, axis=(0,0,1), steps=18, sides=8):
    a,b,c,d=np.array(controls)
    rings=[]
    for i in range(steps+1):
        t=i/steps; u=1-t
        center=u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d
        tangent=normalize(u*u*(b-a)+2*u*t*(c-b)+t*t*(d-c))
        lateral=normalize(np.cross(tangent,axis))
        depth=normalize(np.cross(lateral,tangent))
        rings.append([center + width(t)*math.cos(j*2*pi/sides)*lateral + thickness(t)*math.sin(j*2*pi/sides)*depth for j in range(sides)])
    skin(rings,color,.24)


def plume(path, width, color, axis=(0,0,1)):
    shape=lambda t: max(.008,math.sin(pi*t)**.66)*(1-.18*t)
    sweep(path,lambda t:width*shape(t),lambda t:width*.34*shape(t),color,axis)


# A single continuous breast, upright neck and crown.
profile([(1.02,-.06,0,.03,.03),(1.11,-.04,0,.50,.30),(1.30,.04,0,.85,.48),
 (1.57,.14,0,1.08,.61),(1.92,.17,0,1.18,.68),(2.14,.11,0,1.13,.61),
 (2.31,-.10,0,.92,.54),(2.48,-.41,0,.62,.47),(2.75,-.60,0,.46,.39),
 (3.03,-.70,0,.35,.30),(3.25,-.77,0,.37,.31),(3.46,-.80,0,.33,.275),
 (3.59,-.76,0,.21,.19),(3.64,-.75,0,.015,.015)],bronze)

# The serrated blade of the comb narrows to a scalloped ridge.
outline=[(-1.12,3.44),(-1.19,3.64),(-1.08,3.60),(-1.09,3.84),(-.98,3.73),
 (-.94,3.99),(-.82,3.80),(-.71,4.04),(-.63,3.82),(-.48,3.98),
 (-.47,3.75),(-.30,3.86),(-.33,3.64),(-.20,3.69),(-.27,3.48),(-.51,3.40),(-.78,3.45)]
# Soften the crest into fleshy scallops while keeping its high points distinct.
edges = list(zip(outline, outline[1:] + outline[:1]))
outline = [(x*(1-t)+xx*t, y*(1-t)+yy*t)
           for (x,y),(xx,yy) in edges for t in (.11,.89)]
skin([[(x*f-.72*(1-f),3.58+(y-3.58)*f,z) for x,y in outline]
      for z,f in [(-.115,.01),(-.091,.75),(-.035,1),(.035,1),(.091,.75),(.115,.01)]],crest,.52)

for sign in [-1,1]:
    def mirrored(path):
        return [(x,y,z*sign) for x,y,z in path]
    ellipsoid((-.99,3.16,sign*.15),(.132,.31,.095),crest,-.12)
    ellipsoid((-.87,3.37,sign*.257),(.168,.129,.072),hackle,.14)
    ellipsoid((-.91,3.385,sign*.32),(.052,.049,.024),dark)
    ellipsoid((-.925,3.398,sign*.338),(.019,.017,.013),gold)
    # Primary and covert feathers lie like carved plates along the folded wing.
    ellipsoid((.18,1.94,sign*.47),(.92,.47,.23),wing,.18)
    for row in range(2):
        for j in range(8):
            u=j/7
            x=-.50+.32*u+.13*row
            y=1.98+.30*u+.15*row
            plume(mirrored([(x,y,.61),(x+.25,y-.06,.82),(x+.70,y-.23,.79),
                (.42+.87*u,1.34+.63*u+.12*row,.48+.04*row)]),.137-.029*row,
                (122+row*13+j,125+row*10+j,102+row*7+j))
    # Layered scapulars and long saddle coverts bridge wing and tail.
    for j in range(7):
        u=j/6
        plume(mirrored([(.12+.46*u,2.38,.36),(.44+.42*u,2.31,.56),
             (.74+.42*u,2.06,.65),(.93+.37*u,1.64+.16*u,.45)]),
             .08,(143,143,112))
    # Long sickles rise from the saddle and arch away from the head.
    for j in range(8):
        u=j/7
        plume(mirrored([(.64,1.95,.13+.20*u),(1.10+.18*u,2.38+.73*u,.17+.39*u),
         (1.46+.76*u,2.92+1.50*u,.16+.51*u),(1.44+.91*u,2.49-1.57*u+.11*math.sin(11*u),.12+.59*u)]),
          .14+.085*u,(100+j*4,111+j*3,90+j*3))
    # Fluting on the mantle radiates from the neck onto the breast and back.
    for j in range(13):
        a=.15+(pi-.30)*j/12
        def mantle(x,y,rx,rz):
            return (x+rx*math.cos(a),y,sign*rz*math.sin(a))
        plume([mantle(-.71,3.12,.32,.28),mantle(-.65,2.87,.43,.40),
               mantle(-.46,2.53,.62,.52),mantle(-.28,2.14+.16*math.cos(a),.77,.57)],
               .075,hackle,axis=(math.cos(a),0,sign*math.sin(a)))
    # Drumstick, scaled shank, three gripping toes and rear toe.
    x=-.10+sign*.17; z=sign*.28
    ellipsoid((x,1.20,z),(.235,.38,.204),wing,-.12)
    sweep([(x,1.16,z),(x+.03,.92,z),(x+.11,.57,z),(x+.03,.34,z)],
          lambda t:.088-.019*t,lambda t:.084-.017*t,bronze)
    for j in range(6):
        y=.43+.075*j
        ellipsoid((x+.056,y,z),(.077,.023,.075),hackle)
    for dx,dz in [(-.44,-.15),(-.53,0),(-.38,.21),(.25,-.05)]:
        sweep([(x+.04,.37,z),(x+dx*.2,.32,z+dz*.4),(x+dx*.8,.30,z+dz),
               (x+dx,.235,z+dz)],lambda t:.055*(1-.98*t),lambda t:.052*(1-.98*t),gold)

# Slightly hooked beak, with a second mandible and shadow along the seam.
for y,w,col in [(3.285,.092,bronze),(3.35,.105,gold)]:
    sweep([(-1.04,y,0),(-1.19,y+.02,0),(-1.37,y-.035,0),(-1.46 if col==gold else -1.36,3.232 if col==gold else 3.224,0)],
          lambda t:w*(1-.995*t),lambda t:1.28*w*(1-.995*t),col)

# Chipped basalt: aligned fractures carry through irregular horizontal strata.
count=19
angles=[(j+rng.uniform(-.24,.24))*2*pi/count for j in range(count)]
radii=[rng.uniform(.8,1.14) for _ in angles]
rings=[]
for height,radius in [(.29,.64),(.18,.93),(-.05,1.08),(-.42,1.17),(-.81,1.08),(-1.52,.98),(-2.10,.81)]:
    ring=[]
    for a,r in zip(angles,radii):
        v=radius*r*rng.uniform(.91,1.08)
        ring.append((v*math.cos(a),height+rng.uniform(-.03,.03),v*.80*math.sin(a)))
    rings.append(ring)
skin([[(0,.30,0)]*count]+rings,stone,.96)
Path(__file__).with_name('monument.bin').write_bytes(verts)
