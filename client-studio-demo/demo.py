"""Offline portfolio excerpt: client isolation, human review and checksum delivery.
Uses fabricated byte fixtures only. No media rendering, upload, client contact or production paths."""
import contextlib, fcntl, hashlib, json, os, re, shutil, tempfile, uuid
from datetime import datetime, timezone
from pathlib import Path
CONTACT = "demo@example.invalid"
REASONS = {"missing_setup":"Missing setup","cut_off_payoff":"Cuts before payoff","not_a_highlight":"Weak moment","duplicate":"Duplicate moment","edit_issue":"Caption, framing or audio issue","other":"Other"}

def reserve(path, size=0):
    if shutil.disk_usage(path).free < size:
        raise ValueError("Insufficient fixture disk space")

def clonecopy(src, dst):
    if dst.exists() or dst.is_symlink(): raise ValueError("Destination already exists")
    shutil.copy2(src,dst)

def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")

def new_id(): return uuid.uuid4().hex

def clean(text, n=100):
    text = str(text).strip()
    if not text or len(text)>n or any(ord(c)<32 for c in text): raise ValueError("Enter a readable name or description.")
    return text

def safe_id(value):
    if not re.fullmatch(r"[0-9a-f]{32}",value): raise ValueError("Invalid workspace ID.")
    return value

def read(path, default=None):
    if path.is_symlink(): raise ValueError("Linked workspace metadata is not allowed.")
    try: return json.loads(path.read_text())
    except FileNotFoundError:
        if default is not None: return default
        raise

def put(path,value):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        json.dump(value,f,ensure_ascii=False,indent=2,allow_nan=False); f.write("\n"); f.flush(); os.fsync(f.fileno()); tmp=Path(f.name)
    tmp.replace(path)

def inside(base,path, *, must_exist=True):
    base=base.resolve(strict=True)
    raw=Path(path)
    p=raw.resolve(strict=must_exist)
    if not p.is_relative_to(base) or p==base or raw.is_symlink(): raise ValueError("Path is outside the selected workspace.")
    return p

def regular(base, path):
    p=inside(base,path)
    if not p.is_file(): raise ValueError("File not found in this workspace.")
    return p

def hashfile(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        while data:=f.read(4*1024*1024): h.update(data)
    return h.hexdigest()

class Store:
    def __init__(self,root):
        self.root=root.expanduser().resolve()
        self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
        self.clients=self.root/"clients"; self.clients.mkdir(exist_ok=True,mode=0o700)
        inside(self.root,self.clients)

    @contextlib.contextmanager
    def lock(self):
        with (self.root/"studio.lock").open("a") as f:
            try: fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: raise ValueError("Another client import, scan, render or export is running. Wait for it to finish.")
            yield

    def client(self,cid):
        client=inside(self.clients,self.clients/safe_id(cid))
        inside(client,client/"projects")
        return client

    def project(self,cid,pid):
        base=self.client(cid)/"projects"
        project=inside(base,base/safe_id(pid))
        meta=read(project/"project.json")
        if meta.get("client_id")!=cid or meta.get("id")!=pid:
            raise ValueError("Project does not match the selected client and project.")
        for name in ("sources","state","reports","exports","delivery","assets"):
            inside(project,project/name)
        return project

    def add_client(self,name,email=""):
        name=clean(name)
        if email: email=clean(email,254)
        cid=new_id(); c=self.clients/cid; (c/"projects").mkdir(parents=True,mode=0o700)
        put(c/"client.json",dict(id=cid,name=name,email=email,created=now()))
        return {"id":cid}

    def add_project(self,cid,name,kind,package="Synthetic trial",notes=""):
        name=clean(name); kind=clean(kind); package=clean(package); notes=str(notes)[:1000]
        pid=new_id(); p=self.client(cid)/"projects"/pid; p.mkdir(mode=0o700)
        for d in ("sources","state","reports","exports","delivery","assets"): (p/d).mkdir(mode=0o700)
        put(p/"project.json",dict(id=pid,client_id=cid,name=name,kind=kind,package=package,notes=notes,status="Intake",created=now()))
        put(p/"state/sources.json",[]); put(p/"state/jobs.json",{"jobs":[]})
        return {"id":pid}

    def clips_raw(self,p):
        data=read(p/"state/jobs.json",{"jobs":[]})
        seen=set()
        for job in data["jobs"]:
            for clip in job.get("clips",[]):
                cid=clip.get("id")
                if not isinstance(cid,str) or not cid or cid in seen:
                    raise ValueError("Missing or duplicate clip ID in this review queue.")
                seen.add(cid)
        return data

    def target(self,p,clip_id,data):
        for j in data["jobs"]:
            for c in j.get("clips",[]):
                if c.get("id")==clip_id:
                    if c.get("render",{}).get("vertical")!="complete": raise ValueError("Clip is not ready to review.")
                    return c,regular(p/"exports",p/c["outputs"]["vertical"])
        raise ValueError("Clip not found in this project's review queue.")

    def decision(self,p,clip_id,status,reason,note):
        data=self.clips_raw(p); c,src=self.target(p,clip_id,data)
        if status not in {"approved","rejected","pending"}: raise ValueError("Invalid review decision.")
        if status=="rejected" and reason not in REASONS: raise ValueError("Choose a rejection reason.")
        if status=="rejected" and reason=="other" and not note.strip(): raise ValueError("Explain the rejection.")
        if status=="approved": c["approved_sha256"]=hashfile(src)
        else: c.pop("approved_sha256",None)
        c.update(review=status,reviewed_at=now(),review_revision=int(c.get("review_revision",0))+1)
        c["review_rejection_reason"]=reason if status=="rejected" else None
        c["review_rejection_note"]=note[:500] if status=="rejected" else None
        put(p/"state/jobs.json",data)
        return {"id":clip_id,"status":status}

    def export(self,p):
        data=self.clips_raw(p); selected=[]
        for j in data["jobs"]:
            for c in j.get("clips",[]):
                if c.get("review")=="approved":
                    c,path=self.target(p,c["id"],data); selected.append((c,path))
        if not selected: raise ValueError("Approve at least one completed clip first.")
        reserve(p,sum(path.stat().st_size for c,path in selected))
        for c,path in selected:
            if hashfile(path)!=c.get("approved_sha256"):
                title=c.get("name","Clip")
                raise ValueError(f"Review and approve {title} again. The file changed or its approval predates file verification.")
        batch=p/"delivery"/(datetime.now().strftime("%Y%m%d-%H%M%S")+"-"+new_id()[:6]); batch.mkdir(mode=0o700)
        files=[]
        try:
            for i,(c,path) in enumerate(selected,1):
                stem=re.sub(r"[^\w .-]","_",str(c.get("name","Clip")))[:100].strip(" .") or "Clip"
                dest=batch/(f"{i:02d} - {stem}.mp4")
                clonecopy(path,dest)
                sha=hashfile(dest)
                if sha!=c["approved_sha256"]: raise RuntimeError("Export verification failed.")
                files.append({"file":dest.name,"clip_id":c["id"],"sha256":sha,"bytes":dest.stat().st_size})
            put(batch/"delivery-manifest.json",{"client_id":read(p/"project.json")["client_id"],"project_id":read(p/"project.json")["id"],"created":now(),"files":files,"contact":CONTACT})
        except BaseException:
            shutil.rmtree(batch); raise
        return {"folder":str(batch),"count":len(files)}

def fixture(store):
    client=store.add_client("Synthetic Client")["id"]
    project=store.add_project(client,"Synthetic Project","Education")["id"]
    p=store.project(client,project)
    clip=p/"exports"/"synthetic.mp4"
    # Not playable media: only deterministic bytes for testing approval/export integrity.
    clip.write_bytes(b"SYNTHETIC DEMO FIXTURE - NOT A VIDEO")
    put(p/"state/jobs.json", {"jobs":[{"clips":[{
        "id":"fixture-1","name":"Synthetic teaching clip","render":{"vertical":"complete"},
        "outputs":{"vertical":"exports/synthetic.mp4"},"review":"pending"}]}]})
    return client, project, p

def example():
    with tempfile.TemporaryDirectory() as tmp:
        s=Store(Path(tmp))
        cid,pid,p=fixture(s)
        s.decision(p,"fixture-1","approved","","")
        result=s.export(p)
        manifest=read(Path(result["folder"])/"delivery-manifest.json")
        return {"approved_count":result["count"],"verified":bool(manifest["files"][0]["sha256"])}

if __name__=="__main__":
    print(json.dumps(example(),indent=2))
