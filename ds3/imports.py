# SPDX-License-Identifier: GPL-3.0-or-later
# Lists the PS4 libraries an eboot.bin (decrypted SELF) imports and how many functions from each.
# usage: python3 -I ds3/imports.py <game>/eboot.bin
import struct, sys, math, collections
def load(p):
    f=open(p,'rb').read()
    nseg=struct.unpack_from('<H',f,0x18)[0]
    segs=[struct.unpack_from('<QQQQ',f,0x20+i*0x20) for i in range(nseg)]
    eo=0x20+nseg*0x20
    phoff=struct.unpack_from('<Q',f,eo+32)[0]; phnum=struct.unpack_from('<H',f,eo+56)[0]
    ph=[struct.unpack_from('<IIQQQQQQ',f,eo+phoff+56*i) for i in range(phnum)]
    data={}
    for fl,off,esz,dsz in segs:
        idx=(fl>>20)&0xfff
        if fl&0x800: data[idx]=(off,dsz,fl)  # blocked segment
    return f,ph,data
def seg(f,ph,data,ptype):
    for i,p in enumerate(ph):
        if p[0]==ptype and i in data:
            off,dsz,fl=data[i]; return f[off:off+p[5]], fl
    return None,None
def entropy(b):
    c=collections.Counter(b); n=len(b); return -sum(v/n*math.log2(v/n) for v in c.values())
def _main():
    p=sys.argv[1]
    f,ph,data=load(p)
    code,fl=seg(f,ph,data,1)
    print('code segment flags',hex(fl),'encrypted' if fl&2 else 'plain','entropy(first 1MB)=%.2f'%entropy(code[:1<<20]))
    dl,_=seg(f,ph,data,0x61000000)
    dp=[x for x in ph if x[0]==2][0]; dlp=[x for x in ph if x[0]==0x61000000][0]
    dyn=dl[dp[2]-dlp[2]:dp[2]-dlp[2]+dp[5]]
    tags={}; libs=[]; mods=[]
    for i in range(0,len(dyn),16):
        t,v=struct.unpack_from('<qQ',dyn,i)
        if t==0x61000015 or t==0x61000049: libs.append(v)
        elif t==0x6100000f: mods.append(v)
        else: tags[t]=v
    stro,strsz=tags[0x61000035],tags[0x61000037]
    st=dl[stro:stro+strsz]
    s=lambda o: st[o:st.index(b'\0',o)].decode()
    libid={ (v>>48)&0xffff: s(v&0xffffffff) for v in libs}
    modid={ (v>>48)&0xffff: s(v&0xffffffff) for v in mods}
    syo,sysz=tags[0x61000039],tags[0x6100003f]
    cnt=collections.Counter(); 
    for i in range(syo,syo+sysz,24):
        name,info,other,shndx,val,size=struct.unpack_from('<IBBHQQ',dl,i)
        if shndx==0 and name:
            n=s(name); parts=n.split('#')
            if len(parts)==3:
                import base64
                li=parts[1]; 
                k=0
                for ch in li: k=k*64+"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-".index(ch)
                cnt[libid.get(k,li)]+=1
    print('needed modules:',len(modid)); print('imported functions:',sum(cnt.values()),'from',len(cnt),'libraries')
    for k,v in sorted(cnt.items(),key=lambda x:-x[1]): print('  %-28s %d'%(k,v))
if __name__ == "__main__":
    _main()
