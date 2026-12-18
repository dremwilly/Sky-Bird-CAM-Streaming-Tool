#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Sky Bird CAM - lokaler Live-Client  (VStarcam / PPPP, CS2-Variante)
===================================================================
Direkter Zugriff im Heimnetz ohne Cloud. Video H.264 (2304x1296@15),
optional Ton G.711 A-law 8 kHz mono.

Version 1.0 - U.Wilhelm 18.12.2026

Modi:
  python skybird_live.py --out stream.h264            # Video in Datei
  python skybird_live.py --out stream.h264 --audio     # + Ton -> stream.alaw
  python skybird_live.py --stdout                      # rohes Video nach stdout
  python skybird_live.py --rtsp rtsp://host/pfad --audio   # per ffmpeg nach RTSP (Gateway)
  python skybird_live.py --play [--audio]              # lokal ansehen (ffplay/ffmpeg)
  python skybird_live.py --cmd "2109 2"                # einen Steuerbefehl, Ende

Technik (per Netzwerkanalyse ermittelt): PPPP-Praefix VSTH -> PSK "vstarcam2018".
Login user/pwd + geraetefestes Token (loginpas). Steuerung CGI ueber DRW-Kanal 0.
Medien auf Kanal 1, 32-Byte-Kopf (Magic 0x55AA), Typ@Offset4: 0x00/0x01/0x03=H.264,
0x07=Audio(A-law), 0x63/0x64=Zeitleiste. Laenge@Offset16. Stream-Start:
livestream.cgi?streamid=10 + trans_cmd 2106/8; Audio: audiostream.cgi?streamid=7.
"""
import socket, sys, time, os, struct, argparse, subprocess, threading

T=bytes.fromhex("7c9ce84a13dedcb22f2123e4307b3d8cbc0b270c3cf79ae7087196009785efc11fc4dba1c2ebd901faba3b05b81587832872d18b5ad6da9358feaacc6e1bf0a388ab43c00db545384f502266207f075b14981d9ba72ab9a8cbf1fc4947063eb10e043a945eee541134dd4df9ecc7c9e3781a6f706ba4bda95dd5f8e5bb26af4237d8e1020aae5f1cc573094e6924906d12b319ad748a2940f52dbea559e0f479d24bce8982488425c6912ba2fb8fe9a6b09e3f65f603312eac0f952c5ced39b7336c567eb4a0fd7a815351868d9f77ff6a80dfe2bf10d775645776f355cdd0c818e6364162cf99f2324c67606192cad3ea637d16b68ed46835c3529d46441e17")
def _kh(p):
    k=[0,0,0,0]
    for b in p.encode(): k[0]=(k[0]+b)&255;k[1]=(k[1]-b)&255;k[2]=(k[2]+b//3)&255;k[3]^=b
    return k
_K=_kh("vstarcam2018")
def enc(p):
    o=bytearray();pv=0
    for c in p: e=c^T[(_K[pv&3]+pv)&255];o.append(e);pv=e
    return bytes(o)
def dec(p):
    o=bytearray();pv=0
    for c in p: o.append(c^T[(_K[pv&3]+pv)&255]);pv=c
    return bytes(o)
def log(*x): print(time.strftime("%H:%M:%S"),*x,file=sys.stderr,flush=True)

# ============================================================================
#  KAMERA-KONFIGURATION  - hier pro Kamera anpassen
# ----------------------------------------------------------------------------
#  Fuer eine weitere Kamera im Netz einfach diese Werte austauschen. IP, Token
#  (loginpas) und USERID sind geraetespezifisch und stammen aus der Analyse
#  (siehe PROTOKOLL.md). DEVICE_ID ist die P2P-UID; wird sie gesetzt, verbindet
#  sich der Client nur mit genau dieser Kamera (wichtig bei mehreren im Netz).
#  DEVICE_ID = "" -> erste antwortende Kamera.
# ============================================================================
CAM_IP    = "192.168.xxx.xxxx"      # Kamera IP eintragen
USER      = "admin"                 # defualt user name
PASSWORD  = "888888"                # default admin PW
TOKEN     = "##############"        # loginpas, geraetefest - siehe Readme
USERID    = "##############"        # siehe Readme
DEVICE_ID = ""                      # "" = erste antwortende Kamera, sonst die D_ID der eigenen Kamera verwenden (Bsp.: "VSTH-124189-FUKUV"
# ============================================================================

def format_uid(raw):
    """20-Byte-UID aus P2P_RDY -> \"PRAEFIX-SERIENNR-SUFFIX\" (z.B. VSTH-124189-FUKUV)."""
    try:
        prefix=raw[0:8].rstrip(b"\0").decode("latin1")
        serial=struct.unpack(">I",raw[8:12])[0]
        suffix=raw[12:20].rstrip(b"\0").decode("latin1")
        if prefix and suffix: return f"{prefix}-{serial}-{suffix}"
    except Exception: pass
    return raw.rstrip(b"\0").decode("latin1","replace")

VIDEO_TYPES={0x00,0x01,0x03,0x05,0x10,0x11}
AUDIO_TYPE=0x07
ALAW_SILENCE=0xD5

class Cam:
    def __init__(self,a):
        self.a=a
        self.s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1)
        self.s.setsockopt(socket.SOL_SOCKET,socket.SO_RCVBUF,8*1024*1024)
        self.s.bind(("",0)); self.s.settimeout(0.3)
        if os.name=="nt":
            try:self.s.ioctl(socket.SIO_UDP_CONNRESET,False)
            except Exception:pass
        self.peer=None; self.seq=0
    def _send(self,t,pl=b""):
        if self.peer:self.s.sendto(enc(bytes([0xF1,t])+struct.pack(">H",len(pl))+pl),self.peer)
    def connect(self,timeout=15):
        t0=time.time();last=0
        while time.time()-t0<timeout:
            if time.time()-last>0.4:
                for d in ((self.a.ip,32108),("255.255.255.255",32108)):self.s.sendto(enc(b"\xf1\x30\x00\x00"),d)
                last=time.time()
            try:d,ad=self.s.recvfrom(65535)
            except (socket.timeout,ConnectionResetError,OSError):continue
            p=dec(d)
            if p[:1]!=b"\xf1":continue
            if p[1]==0x41:self.peer=ad;self._send(0x41,p[4:])
            elif p[1]==0x42:
                uid=format_uid(p[4:24])
                want=getattr(self.a,"device_id","") or ""
                if want and uid!=want:
                    continue   # andere Kamera im Netz -> ignorieren
                self.peer=ad;self._send(0x42,p[4:])
                log("verbunden mit",uid,"@",ad);return True
        return False
    def cgi(self,path):
        a=self.a
        auth=f"loginuse={a.user}&user={a.user}&pwd={a.pw}"
        if a.userid:auth+=f"&userId={a.userid}"
        auth+=f"&loginpas={a.token or a.pw}&"
        url=path+("&" if "?" in path else "?")+auth
        body=b"\x01\x0a\x00"+struct.pack(">H",len(url)+4)+b"\x00\x00\x00GET "+url.encode()
        self._send(0xD0,b"\xd1\x00"+struct.pack(">H",self.seq)+body);self.seq+=1
    def ack(self,ch,seq):self._send(0xD1,bytes([0xD1,ch,0,1])+struct.pack(">H",seq))
    def start(self):
        self.cgi("/check_user.cgi");time.sleep(0.15)
        for _ in range(3):
            self.cgi(f"/livestream.cgi?streamid={self.a.stream}&substream={self.a.substream}")
            self.cgi("/trans_cmd_string.cgi?cmd=2106&command=8")
            if self.a.audio:self.cgi("/audiostream.cgi?streamid=7")
            time.sleep(0.25)
    def stop(self):
        try:
            if self.a.audio:self.cgi("/audiostream.cgi?streamid=16")
            self.cgi("/livestream.cgi?streamid=16")
        except Exception:pass
        self._send(0xF0)

def parse_ch1(buf, on_video, on_audio):
    """Kanal-1-Frames laengenbasiert trennen; nach Typ@Offset4 verteilen."""
    off=0; n=len(buf)
    while off+32<=n:
        if buf[off]!=0x55 or buf[off+1]!=0xAA:
            k=buf.find(b"\x55\xaa",off+1)
            if k<0:off=n;break
            off=k;continue
        tp=buf[off+4]; L=struct.unpack("<I",buf[off+16:off+20])[0]
        if L>5000000:off+=2;continue
        if off+32+L>n:break
        pay=buf[off+32:off+32+L]
        if tp in VIDEO_TYPES: on_video(pay)
        elif tp==AUDIO_TYPE: on_audio(pay)
        off+=32+L
    return buf[off:]

class AudioPacer(threading.Thread):
    """Serviert konstant 8000 B/s A-law an ffmpeg (TCP). Echte Frames wenn da, sonst Stille."""
    def __init__(self,port):
        super().__init__(daemon=True); self.port=port; self.buf=bytearray()
        self.lock=threading.Lock(); self.run_=True; self.conn=None
    def feed(self,data):
        with self.lock: self.buf+=data
    def run(self):
        srv=socket.socket(); srv.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        srv.bind(("127.0.0.1",self.port)); srv.listen(1); srv.settimeout(10)
        try: self.conn,_=srv.accept()
        except Exception: log("ffmpeg hat Audio-Port nicht verbunden"); return
        CHUNK=160; INTERVAL=0.02   # 160 B / 20 ms = 8000 B/s
        nextt=time.time()
        while self.run_:
            with self.lock:
                if len(self.buf)>=CHUNK: out=bytes(self.buf[:CHUNK]); del self.buf[:CHUNK]
                elif len(self.buf)>0:   out=bytes(self.buf)+bytes([ALAW_SILENCE])*(CHUNK-len(self.buf)); self.buf.clear()
                else:                   out=bytes([ALAW_SILENCE])*CHUNK
            try: self.conn.sendall(out)
            except Exception: break
            nextt+=INTERVAL; dt=nextt-time.time()
            if dt>0: time.sleep(dt)
            else: nextt=time.time()
    def stop(self):
        self.run_=False
        try: self.conn and self.conn.close()
        except Exception: pass

def stream_loop(cam, on_video, on_audio):
    cam.start()
    buf=bytearray(); got={}; nxt=None; la=time.time()
    tend=time.time()+cam.a.sec if cam.a.sec>0 else None; first=False
    while tend is None or time.time()<tend:
        try:d,_=cam.s.recvfrom(65535)
        except (socket.timeout,ConnectionResetError,OSError):
            if time.time()-la>1: cam._send(0xE0); la=time.time()
            continue
        p=dec(d)
        if p[:1]!=b"\xf1":continue
        t=p[1]
        if t==0xE0: cam._send(0xE1)
        elif t==0xF0: log("Kamera hat beendet"); return True
        elif t==0xD0 and len(p)>=8 and p[4]==0xD1:
            ch=p[5]; seq=struct.unpack(">H",p[6:8])[0]; data=p[8:]
            cam.ack(ch,seq)
            if ch==1:
                if not first: log("Medien laufen, seq",seq); first=True
                got[seq]=data
                if nxt is None: nxt=seq
                while nxt in got: buf+=got.pop(nxt); nxt=(nxt+1)&0xFFFF
                try: buf=bytearray(parse_ch1(buf,on_video,on_audio))
                except (BrokenPipeError,OSError): log("Ausgabe geschlossen"); return True
    return True

def setup_ffmpeg(a):
    """Startet ffmpeg (Video via stdin, Audio via lokalem TCP). Gibt (proc,pacer,vsink,asink)."""
    aport=0
    if a.audio:
        tmp=socket.socket(); tmp.bind(("127.0.0.1",0)); aport=tmp.getsockname()[1]; tmp.close()
    cmd=["ffmpeg","-hide_banner","-loglevel","warning","-use_wallclock_as_timestamps","1","-f","h264","-i","pipe:0"]
    if a.audio:
        cmd+=["-use_wallclock_as_timestamps","1","-f","alaw","-ar","8000","-ac","1","-i",f"tcp://127.0.0.1:{aport}",
              "-map","0:v","-map","1:a","-c:v","copy","-c:a","aac","-b:a","32k"]
    else:
        cmd+=["-c:v","copy"]
    cmd+=["-f","rtsp","-rtsp_transport","tcp",a.rtsp]
    pacer=None
    if a.audio: pacer=AudioPacer(aport); pacer.start()
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    vsink=proc.stdin
    asink=(lambda d: pacer.feed(d)) if a.audio else (lambda d: None)
    return proc,pacer,vsink,asink

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--ip",default=CAM_IP); ap.add_argument("--user",default=USER)
    ap.add_argument("--pass",dest="pw",default=PASSWORD); ap.add_argument("--token",default=TOKEN)
    ap.add_argument("--userid",default=USERID)
    ap.add_argument("--device-id",dest="device_id",default=DEVICE_ID)
    ap.add_argument("--stream",default="10"); ap.add_argument("--substream",default="1")
    ap.add_argument("--out",default="stream.h264"); ap.add_argument("--stdout",action="store_true")
    ap.add_argument("--play",action="store_true"); ap.add_argument("--rtsp",default=None)
    ap.add_argument("--audio",action="store_true"); ap.add_argument("--sec",type=float,default=0)
    ap.add_argument("--loop",action="store_true"); ap.add_argument("--cmd",default=None)
    a=ap.parse_args()

    if a.cmd:
        c=a.cmd.split(); cam=Cam(a)
        if not cam.connect(): log("keine Verbindung"); sys.exit(1)
        cam.cgi(f"/trans_cmd_string.cgi?cmd={c[0]}&command={c[1]}")
        log(f"Befehl cmd={c[0]} command={c[1]} gesendet"); time.sleep(1); cam._send(0xF0); return

    # Datei-/stdout-Senken (brauchen kein ffmpeg)
    static_vf=static_af=None
    if not a.rtsp and not a.play:
        if a.stdout: base_vsink=sys.stdout.buffer; base_asink=lambda d:None
        else:
            static_vf=open(a.out,"wb"); base_vsink=static_vf
            static_af=open(os.path.splitext(a.out)[0]+".alaw","wb") if a.audio else None
            base_asink=(lambda d: static_af.write(d)) if static_af else (lambda d: None)

    try:
        while True:
            cam=Cam(a)
            if not cam.connect():
                log("keine Verbindung (Kamera schlaeft?)")
                if not a.loop: break
                time.sleep(3); continue
            ff=pacer=None
            if a.rtsp:
                ff,pacer,vsink,asink=setup_ffmpeg(a)
            elif a.play:
                ff=subprocess.Popen(["ffplay","-fflags","nobuffer","-flags","low_delay","-f","h264","-framerate","15","-i","pipe:0"],stdin=subprocess.PIPE)
                vsink=ff.stdin; asink=lambda d:None
            else:
                vsink=base_vsink; asink=base_asink
            def on_video(pay,_v=vsink): _v.write(pay); _v.flush()
            def on_audio(pay,_a=asink): _a(pay)
            try:
                stream_loop(cam,on_video,on_audio)
            finally:
                try: cam.stop()
                except Exception: pass
                if pacer: pacer.stop()
                if ff:
                    try: ff.stdin and ff.stdin.close()
                    except Exception: pass
                    try: ff.wait(timeout=3)
                    except Exception: ff.kill()
            if not a.loop: break
            time.sleep(3)
    except KeyboardInterrupt: pass
    finally:
        if static_vf: static_vf.close()
        if static_af: static_af.close()
        log("Ende")

if __name__=="__main__": main()
