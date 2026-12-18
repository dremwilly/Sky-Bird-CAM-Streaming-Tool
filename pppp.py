# PPPP (VStarcam/CS2) XOR-Obfuskation - Referenz
# PSK fuer UID-Praefix VSTH = "vstarcam2018"
T = bytes.fromhex("7c9ce84a13dedcb22f2123e4307b3d8cbc0b270c3cf79ae7087196009785efc11fc4dba1c2ebd901faba3b05b81587832872d18b5ad6da9358feaacc6e1bf0a388ab43c00db545384f502266207f075b14981d9ba72ab9a8cbf1fc4947063eb10e043a945eee541134dd4df9ecc7c9e3781a6f706ba4bda95dd5f8e5bb26af4237d8e1020aae5f1cc573094e6924906d12b319ad748a2940f52dbea559e0f479d24bce8982488425c6912ba2fb8fe9a6b09e3f65f603312eac0f952c5ced39b7336c567eb4a0fd7a815351868d9f77ff6a80dfe2bf10d775645776f355cdd0c818e6364162cf99f2324c67606192cad3ea637d16b68ed46835c3529d46441e17")
def keyhash(psk):
    k=[0,0,0,0]
    for b in psk.encode():
        k[0]=(k[0]+b)&255; k[1]=(k[1]-b)&255; k[2]=(k[2]+b//3)&255; k[3]^=b
    return k
def make(psk="vstarcam2018"):
    K=keyhash(psk)
    def enc(p):
        o=bytearray(); prev=0
        for c in p: e=c^T[(K[prev&3]+prev)&255]; o.append(e); prev=e
        return bytes(o)
    def dec(p):
        o=bytearray(); prev=0
        for c in p: o.append(c^T[(K[prev&3]+prev)&255]); prev=c
        return bytes(o)
    return enc,dec
if __name__=="__main__":
    enc,dec=make()
    assert enc(b"\xf1\x30\x00\x00").hex()=="49b573d5"
    print("ok, PSK vstarcam2018 bestaetigt")
