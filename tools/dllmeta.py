"""Read the .NET metadata of a DLL (no dnSpy, no Mono needed): types, fields with their types, methods with their
signatures. Used to check the game's classes before writing plugin code, and to check a rebuilt modded DLL.

  python tools/dllmeta.py Assembly-CSharp.dll ReinforcementsController Reinforcement     # classes and nested ones
  python tools/dllmeta.py Assembly-CSharp.dll ~Reinforc                                  # names containing ...
  python tools/dllmeta.py Assembly-CSharp.dll --list                                     # every type
  python tools/dllmeta.py Assembly-CSharp.dll --check                                    # the UgcwAi classes of this version

(WIP27, 2026-12-04: written to read Reinforcement.Data and UnitActionMove for the reinforcement schedule.)
"""
import struct,sys
data=open(sys.argv[1],'rb').read()
pe=struct.unpack_from('<I',data,0x3c)[0]
nsec=struct.unpack_from('<H',data,pe+6)[0]; optsz=struct.unpack_from('<H',data,pe+20)[0]
opt=pe+24; magic=struct.unpack_from('<H',data,opt)[0]
dd=opt+(96 if magic==0x10b else 112)
cli_rva=struct.unpack_from('<I',data,dd+14*8)[0]
secs=[]
s=opt+optsz
for i in range(nsec):
    vs,va,rs,rp=struct.unpack_from('<IIII',data,s+i*40+8); secs.append((va,max(vs,rs),rp))
def off(rva):
    for va,sz,rp in secs:
        if va<=rva<va+sz: return rva-va+rp
md_rva=struct.unpack_from('<I',data,off(cli_rva)+8)[0]; md=off(md_rva)
vlen=struct.unpack_from('<I',data,md+12)[0]; p=md+16+vlen+2
nstreams=struct.unpack_from('<H',data,p)[0]; p+=2; streams={}
for i in range(nstreams):
    o,sz=struct.unpack_from('<II',data,p); p+=8
    e=data.index(b'\0',p); name=data[p:e].decode(); p=(e+4)&~3; streams[name]=(md+o,sz)
T=streams.get('#~',streams.get('#-'))[0]
hs=data[T+6]; valid=struct.unpack_from('<Q',data,T+8)[0]
q=T+24; rows={}
for i in range(64):
    if valid>>i&1: rows[i]=struct.unpack_from('<I',data,q)[0]; q+=4
S=4 if hs&1 else 2; G=4 if hs&2 else 2; B=4 if hs&4 else 2
def idx(t): return 4 if rows.get(t,0)>0xffff else 2
def cidx(tabs,bits): return 4 if max(rows.get(t,0) for t in tabs)>=(1<<(16-bits)) else 2
TDOR=cidx([2,1,27],2); HC=cidx([4,8,23],2); HCA=cidx([6,4,1,2,8,9,10,0,14,23,26,27,32,35,38,39,40,42,44,43],5)
HFM=cidx([4,8],1); HDS=cidx([2,6,32],2); MRP=cidx([2,1,26,6,27],3); HS=cidx([20,23],1); MDOR=cidx([6,10],1)
MF=cidx([4,6],1); IMPL=cidx([38,35,39],2); CAT=cidx([6,10],3); RS=cidx([0,26,35,1],2); TOMD=cidx([2,6],1)
schema={0:[2,S,G,G,G],1:[RS,S,S],2:[4,S,S,TDOR,idx(4),idx(6)],3:[idx(4)],4:[2,S,B],5:[idx(6)],
6:[4,2,2,S,B,idx(8)],7:[idx(8)],8:[2,2,S],9:[idx(2),TDOR],10:[MRP,S,B],11:[2,HC,B],12:[HCA,CAT,B],13:[HFM,B],
14:[2,HDS,B],15:[2,4,idx(2)],16:[4,idx(4)],17:[B],18:[idx(2),idx(20)],19:[idx(20)],20:[2,S,TDOR],21:[idx(2),idx(23)],
22:[idx(23)],23:[2,S,B],24:[2,idx(6),HS],25:[idx(2),MDOR,MDOR],26:[S],27:[B],28:[2,MF,S,idx(26)],29:[4,idx(4)],
30:[4,4],31:[4],32:[4,2,2,2,2,4,B,S,S],33:[4],34:[4,4,4],35:[2,2,2,2,4,B,S,S,B],36:[4,idx(35)],37:[4,4,4,idx(35)],
38:[4,S,B],39:[4,4,S,S,IMPL],40:[4,4,S,IMPL],41:[idx(2),idx(2)],42:[2,2,TOMD,S],43:[MDOR,B],44:[idx(42),TDOR]}
tables={}
for t in sorted(rows):
    cols=schema[t]; rs=sum(cols); lst=[]
    for r in range(rows[t]):
        vals=[];o=q
        for c in cols: vals.append(struct.unpack_from('<H' if c==2 else '<I',data,o)[0]); o+=c
        lst.append(vals); q+=rs
    tables[t]=lst
Sh=streams['#Strings'][0]; Bh=streams['#Blob'][0]
def st(i): e=data.index(b'\0',Sh+i); return data[Sh+i:e].decode('utf8','replace')
def blob(i):
    p=Bh+i;b=data[p]
    if b&0x80==0: n=b;p+=1
    elif b&0xC0==0x80: n=((b&0x3f)<<8)|data[p+1];p+=2
    else: n=((b&0x1f)<<24)|(data[p+1]<<16)|(data[p+2]<<8)|data[p+3];p+=4
    return data[p:p+n]
tdefs=tables[2]; trefs=tables[1]
nested={r[0]:r[1] for r in tables.get(41,[])}
def tdname(i):
    r=tdefs[i-1]; n=(st(r[2])+'.' if st(r[2]) else '')+st(r[1])
    if i in nested: n=tdname(nested[i])+'+'+st(r[1])
    return n
def tdor(v):
    tag=v&3; i=v>>2
    if tag==0: return tdname(i)
    if tag==1: return st(trefs[i-1][1])
    return 'TypeSpec#%d'%i
EL={1:'void',2:'bool',3:'char',4:'sbyte',5:'byte',6:'short',7:'ushort',8:'int',9:'uint',10:'long',11:'ulong',12:'float',13:'double',14:'string',0x18:'IntPtr',0x19:'UIntPtr',0x1c:'object'}
def cu(b,p):
    x=b[p]
    if x&0x80==0: return x,p+1
    if x&0xC0==0x80: return ((x&0x3f)<<8)|b[p+1],p+2
    return ((x&0x1f)<<24)|(b[p+1]<<16)|(b[p+2]<<8)|b[p+3],p+4
def ty(b,p):
    e=b[p];p+=1
    if e in EL: return EL[e],p
    if e in (0x11,0x12): v,p=cu(b,p); return tdor(v),p
    if e==0x1d: t,p=ty(b,p); return t+'[]',p
    if e==0x0f: t,p=ty(b,p); return t+'*',p
    if e==0x10: t,p=ty(b,p); return 'ref '+t,p
    if e==0x15:
        t,p=ty(b,p); n,p=cu(b,p); a=[]
        for _ in range(n): x,p=ty(b,p); a.append(x)
        return t+'<'+','.join(a)+'>',p
    if e in (0x13,0x1e): n,p=cu(b,p); return ('!' if e==0x13 else '!!')+str(n),p
    if e==0x14:
        t,p=ty(b,p); rank,p=cu(b,p); ns,p=cu(b,p)
        for _ in range(ns): _,p=cu(b,p)
        nl,p=cu(b,p)
        for _ in range(nl): _,p=cu(b,p)
        return t+'[%s]'%(','*(rank-1)),p
    if e in (0x1f,0x20): v,p=cu(b,p); return ty(b,p)
    return '?%x'%e,p
def fsig(i):
    b=blob(i)
    try: return ty(b,1)[0]
    except Exception as ex: return '?'
def msig(i):
    b=blob(i)
    try:
        p=0;cc=b[p];p+=1
        if cc&0x10: _,p=cu(b,p)
        n,p=cu(b,p); ret,p=ty(b,p); a=[]
        for _ in range(n): x,p=ty(b,p); a.append(x)
        return ret,a
    except Exception: return '?',[]
want=[w for w in sys.argv[2:] if w != '--check']
fields=tables[4]; meths=tables[6]
for i,r in enumerate(tdefs,1):
    name=tdname(i)
    if not any((w[1:] in name) if w.startswith("~") else (w==name or name.startswith(w+"+")) for w in want): continue
    flist=r[4]; fend=tdefs[i][4] if i<len(tdefs) else len(fields)+1
    mlist=r[5]; mend=tdefs[i][5] if i<len(tdefs) else len(meths)+1
    print('class',name,': base',tdor(r[3]) if r[3] else '-')
    for f in range(flist,fend):
        fr=fields[f-1]; acc={1:'private',6:'public',3:'internal',4:'protected'}.get(fr[0]&7,'?')
        print('   F',acc,('static ' if fr[0]&0x10 else '')+fsig(fr[2]),st(fr[1]))
    for m in range(mlist,mend):
        mr=meths[m-1]; ret,a=msig(mr[4])
        print('   M',('public ' if mr[2]&7==6 else '')+('static ' if mr[2]&0x10 else '')+ret,st(mr[3])+'('+', '.join(a)+')')
if want==['--list']:
    for i in range(1,len(tdefs)+1): print(tdname(i))
    print('--- typerefs'); [print('ref',st(r[2]),st(r[1])) for r in trefs]

REQUIRED = {   # class -> methods that must exist (this version's plugin)
    "UgcwAi.Reinforcements": ["Describe"],
    "UgcwAi.Snapshot": ["Build"],
    "UgcwAi.Commands": [], "UgcwAi.Orders": [], "UgcwAi.Reflexes": [], "UgcwAi.UnitExtras": [],
    "UgcwAi.MissionGoals": [], "UgcwAi.TerrainScan": [], "UgcwAi.BattleResult": [], "UgcwAi.Runner": [],
    "UgcwAi.Bootstrap": [], "UgcwAi.Bridge": [], "UgcwAi.AiThoughtsPanel": [],
}
if "--check" in sys.argv[2:]:
    names = {tdname(i): i for i in range(1, len(tdefs) + 1)}
    bad = 0
    for cls, ms in REQUIRED.items():
        i = names.get(cls)
        if i is None:
            print("MISSING", cls); bad += 1; continue
        lo = tdefs[i - 1][5]; hi = tdefs[i][5] if i < len(tdefs) else len(meths) + 1
        have = {st(meths[m - 1][3]) for m in range(lo, hi)}
        miss = [m for m in ms if m not in have]
        print(("OK      " if not miss else "MISSING ") + cls + ("" if not miss else " (" + ", ".join(miss) + ")"))
        bad += bool(miss)
    # Snapshot.Build writes the "reinforcements" key: the literal is in the #US heap only when the line was added
    us = streams.get("#US")
    if us and "reinforcements".encode("utf-16-le") not in data[us[0]:us[0] + us[1]]:
        print('MISSING the "reinforcements" key in Snapshot.Build (add the WIP27 line)'); bad += 1
    print("DLL check:", "all good" if not bad else "%d problem(s)" % bad)
    sys.exit(1 if bad else 0)
